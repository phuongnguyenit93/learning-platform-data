# `FlowExecutionRepository`: Responsibilities for Saving, Restoring, and Removing Flow Executions

## Learning Objectives

Spring Web Flow lets you model a multi-step web journey using **state**, **event**, **transition**, and **subflow**. A user might be filling out a form in a `view-state`, pause for a few minutes, and then send the next HTTP request to complete the journey. To resume from the exact step, the system must remember the execution state of the flow across requests.

This lesson in the **Execution Storage** chapter explains the role of **`FlowExecutionRepository`**: saving an active flow execution, restoring it when the next request arrives, and removing it when the flow ends. After completing this lesson, you will be able to:

- Distinguish between **flow definition**, **flow execution**, **flow execution key**, **conversation**, and **snapshot**.
- Accurately describe the **save → restore → update → remove** lifecycle.
- Identify the core methods of `FlowExecutionRepository` in Spring Web Flow 3.x.
- Explain the purpose of repository locks, execution limits, and snapshot limits.
- Diagnose errors related to expired sessions, invalid keys, concurrent access, and already-removed state.
- Distinguish storing navigation state in the repository from persisting long-lived business data in a database.

## 1. The Problem: HTTP Does Not Keep a Java Thread Waiting Between Two Button Clicks

Consider a service registration workflow:

```text
Enter Details → Review → Confirm → Complete
```

When the user is on the **Review** screen, the request that rendered this screen has already **ended**. A few minutes later, they click **Confirm**, sending a **new** HTTP request. No Java thread sits waiting between those two requests.

However, the new request needs to know:

1. **Which flow execution** does the user belong to? One person can open multiple tabs, each starting a different registration.
2. **Which state** has the flow reached? It might be `review`, not `completed` yet.
3. Where is the **entered data**? For example, `flowScope.registrationDraft`.
4. Is there an active **subflow** or snapshot history that needs to be restored?
5. After handling the `confirm` event, should the new state continue to be saved, or has the flow ended and should it be removed?

Spring Web Flow solves this by separating the **flow definition** from the **execution state of one user at a given point in time**.

| Concept | Represents | Example |
| --- | --- | --- |
| `FlowDefinition` | Configured flow structure: states, events, transitions, actions | XML defining `registration-flow` |
| `FlowExecution` | A **specific running instance** of a flow, with its current state and data | Tab A is at `review` with draft A |
| `FlowExecutionKey` | Identifier used to look up a managed execution/snapshot | An opaque value appearing in the flow execution URL |
| `FlowExecutionRepository` | Component that manages saving, restoring, and removing `FlowExecution` instances | Component used by `FlowExecutor` |
| `Conversation` | Context managing the lifecycle of a logical flow execution | Group of states/snapshots belonging to the same run |
| `Snapshot` | A point-in-time capture of execution state | The state when at `enterDetails` |

A **flow definition** is shared across many users, while each user or launch has its own **flow execution**. The repository manages active executions; it does not need to duplicate the XML definition for each request.

## 2. Where Does `FlowExecutionRepository` Fit in the Architecture?

In a Spring MVC application integrated with Spring Web Flow, an HTTP request for a flow typically goes through the MVC integration layer to `FlowExecutor`. The executor starts or resumes the flow and uses the repository to manage executions.

```mermaid
flowchart TD
    U["Browser / HTTP request"] --> MVC["Spring MVC + FlowHandlerAdapter"]
    MVC --> E["FlowExecutor"]
    E --> R["FlowExecutionRepository"]
    E --> F["FlowExecution: state, scopes, subflows"]
    R <--> C["ConversationManager / state store"]
    R <--> S["Flow execution snapshots"]
    F --> V["Render view or execute action"]
    V --> U
```

Each component has a distinct responsibility:

- **FlowExecutor** coordinates starting a flow, resuming it when an event arrives, and ending the flow.
- **FlowExecution** holds the state of a run: current state, scope data, subflow stack, and other information needed to continue.
- **FlowExecutionRepository** preserves the ability to retrieve the execution after the previous request has finished.
- **ConversationManager** manages the conversation context used by the repository implementation; in typical web setups, data is commonly tied to the HTTP session.
- **Snapshot factory** can create/restore execution snapshots to support navigation history, depending on configuration.

`FlowExecutionRepository` is an **infrastructure interface**, not where you declare transitions or place business logic. In normal flows, the application configures `FlowExecutor` and lets the framework invoke the repository automatically; controllers or business services do not need to manually fetch and save the execution on every request.

## 3. Three Core Responsibilities: Save, Restore, Remove

### 3.1. Saving an Active Execution

When a flow starts, Spring Web Flow creates a `FlowExecution` and runs until it reaches a wait point, such as a `view-state` displaying a form. So that the user can click a button in a later request, the execution state must be saved by the repository.

Suppose the user opens the form:

```text
Request #1: GET /registration
  → Launch flow "registration"
  → Enter state "enterDetails"
  → flowScope.registrationDraft is created
  → Save active execution
  → Render form and return HTTP response
```

At this point:

- Request #1 has completed.
- The flow is **still active**.
- The repository holds enough state for the framework to resume the flow later.
- The browser receives a **flow execution key** in the URL or via the key-passing mechanism supported by Web Flow.

In the API, saving/updating is represented by:

```java
void putFlowExecution(FlowExecution flowExecution);
```

This is an **API signature for recognition**, not an invitation for application code to call this method directly after every controller. `FlowExecutor` handles the normal lifecycle.

**Note on the word "save":** the repository saves the **execution state of the journey**, which does not mean a completed registration record has been written to the business database. Persisting an official order/registration is the responsibility of the business service at an appropriate step in the flow.

### 3.2. Restoring an Execution to Handle a New Event

The user fills out the form, clicks **Next**, and the browser sends a request:

```text
Request #2: POST /registration?execution=<flow-execution-key>
  form: fullName=...
  event: next
```

The diagram above is conceptual; the actual URL parameter name and event submission mechanism depend on your Web Flow integration and UI. The key should be treated as an **opaque identifier** managed by the framework, not constructed manually from state names or user info.

Processing sequence:

1. The Web Flow layer extracts the key string sent in the request.
2. The repository **parses the key** into a `FlowExecutionKey`.
3. The framework acquires the corresponding **lock** to control concurrent access to the execution.
4. The repository **restores the managed `FlowExecution`**.
5. The executor applies the `next` event, binding/validation if configured, and executes the transition.
6. If the flow remains active, the repository saves the updated state to wait for the next request.

The restoration method is:

```java
FlowExecution getFlowExecution(FlowExecutionKey key);
```

The result is a restored execution with enough context to continue. To locate the right execution, the repository uses the key; **it does not create a brand-new flow when the old key is no longer valid**.

### 3.3. Removing an Execution When the Flow Ends

The user confirms completion, and the flow reaches the final `end-state`:

```text
Request #3: POST /registration?execution=<current-key>
  → Restore execution at "review"
  → Receive event "confirm"
  → Call service to finalize registration
  → Reach end-state "completed"
  → Remove execution from repository
  → Return completion result to browser
```

The repository provides the method:

```java
void removeFlowExecution(FlowExecution flowExecution);
```

When the flow execution is no longer active, the framework removes the saved state and associated conversation context according to the repository's mechanism. With `DefaultFlowExecutionRepository`, when a logical execution completes, the snapshots of that execution are also invalidated.

This has an important consequence: re-submitting the URL/key of a finished execution **is not a valid way to re-run the confirmation step**. The application should display a durable result page or let the user start a new flow when needed.

**Do not confuse removing an execution with deleting business data.** Ending a flow and removing the stored flow state does not mean deleting the user profile, confirmed order, or database records.

## 4. The Lifecycle from the Repository's Perspective

```mermaid
sequenceDiagram
    participant B as Browser
    participant X as FlowExecutor
    participant R as FlowExecutionRepository
    participant F as FlowExecution
    B->>X: Start flow
    X->>F: Initialize + run to view-state
    X->>R: putFlowExecution(execution)
    X-->>B: Render form + execution key
    Note over B,R: Do not keep HTTP request open while user types
    B->>X: Event next + execution key
    X->>R: parseFlowExecutionKey / getLock
    X->>R: getFlowExecution(key)
    R-->>X: Restored execution
    X->>F: Binding, validation, transition
    X->>R: putFlowExecution(execution) if still active
    X-->>B: Render next screen
    B->>X: Event confirm + execution key
    X->>R: getLock + getFlowExecution(key)
    R-->>X: Execution at review
    X->>F: Process confirm → end-state
    X->>R: removeFlowExecution(execution)
    X-->>B: Completion result
```

This is a **conceptual sequence** for understanding component responsibilities. In actual execution, key generation, snapshot/redirect timing, lock operations, and internal callback ordering depend on the implementation and configuration. The semantic invariant is: **active executions are saved; executions are restored on resume; finished executions are removed**.

## 5. `FlowExecutionRepository` API in Spring Web Flow 3.x

The `org.springframework.webflow.execution.repository.FlowExecutionRepository` interface provides five main methods:

| Method | Meaning | When Relevant? |
| --- | --- | --- |
| `parseFlowExecutionKey(String encodedKey)` | Converts the key string into a `FlowExecutionKey` object | When a request sends a key to resume a flow |
| `getLock(FlowExecutionKey key)` | Obtains the lock corresponding to the execution | Before reading/modifying/removing an execution to ensure synchronization |
| `getFlowExecution(FlowExecutionKey key)` | Restores an execution by key | When resuming a flow in a new request |
| `putFlowExecution(FlowExecution execution)` | Saves or updates an active execution | When the flow pauses to wait for continuation |
| `removeFlowExecution(FlowExecution execution)` | Removes an inactive execution | When the logical flow execution ends |

These are the interface signatures in Web Flow 3.x. You may encounter Web Flow **1.x** documentation with different methods such as `generateKey(...)` and `putFlowExecution(key, execution)`; do not copy signatures from that legacy branch into a project using the newer version.

Here is one way to express the lifecycle in **pseudocode**:

```text
if request is the initial launch:
    execution = FlowExecutor creates and launches the flow
else:
    key = repository.parseFlowExecutionKey(encodedKey)
    lock = repository.getLock(key)
    lock.lock()
    try:
        execution = repository.getFlowExecution(key)
        FlowExecutor resumes execution with the request event
        if execution is still active:
            repository.putFlowExecution(execution)
        else:
            repository.removeFlowExecution(execution)
    finally:
        lock.unlock()
```

The snippet above only illustrates responsibilities. **Do not use it as controller code to replace `FlowExecutor`**: the real executor also handles key creation, request context management, events, rendering, locking, snapshots, and error paths.

### Why Is `FlowExecutionLock` Needed?

A user might double-click a button, the browser might send two requests, or two tabs might use the same key. If two requests modify the execution concurrently without synchronization:

```text
Request A reads state "review"      Request B reads state "review"
        ↓                                ↓
Request A updates data             Request B updates data
        ↓                                ↓
Request A saves new state          Request B overwrites with stale state
```

The lock serializes access to the execution according to the repository's mechanism. A safe rule whenever interacting with the repository directly is to **acquire the lock before restoring/modifying/saving/removing**, and always call `unlock()` in `finally`. Even so, the repository lock does not replace database transaction control and does not guarantee that business operations like payments run only once in every situation.

## 6. Execution Key, Conversation, and Snapshot

### 6.1. What Is a Flow Execution Key Used For?

`FlowExecutionKey` is the identifier the repository uses to locate a managed execution. An illustrative URL might look like:

```text
/checkout?execution=e1s2
```

In some implementations, a format like `e1s2` encodes conversation/execution and snapshot information. **This is only an example of a key format**, not a stable contract for the application to parse or construct manually.

What you should do:

- Let Web Flow generate and pass the current URL/key to the view.
- Submit flow-continuation requests through the URL provided by the framework.
- Do not store the key as a business identifier or primary key in the database.
- Do not infer the current state from characters inside the key.

The key identifies **restorable flow state**, while deciding whether a user is allowed to view/edit data is the responsibility of authentication, authorization, and business logic layers.

### 6.2. Conversation Manages a Logical Run

A `Conversation` represents the context of a logical execution managed by the repository. A single user session can hold **multiple** flow executions/conversations, such as when two independent checkout tabs are open.

`DefaultFlowExecutionRepository` works with `ConversationManager`: when an execution is assigned a persistent key, the repository can start a conversation; when the flow ends, the repository ends the corresponding conversation. Where the conversation is stored depends on the `ConversationManager` and underlying configuration.

**A Web Flow conversation is not equivalent to the entire HTTP session**. An HTTP session can contain multiple conversations; when one conversation ends, other session data is not automatically deleted.

### 6.3. What Is a Snapshot, and Is It a New Execution?

A snapshot is a **point-in-time capture of state** for an execution. For example, a flow might go through:

```text
Snapshot S1: enterAddress, initial data
Snapshot S2: reviewOrder, entered data
Snapshot S3: shippingOptions, selected shipping option
```

If the repository retains old snapshots, the system can support certain back-navigation behaviors via browser history. Each snapshot is a **state milestone of the same logical run**, not necessarily a new flow.

`DefaultFlowExecutionRepository` uses `FlowExecutionSnapshotFactory` to create/restore snapshots and manages history in `FlowExecutionSnapshotGroup`. A snapshot implementation may rely on Java serialization; therefore, object graphs in scope should be evaluated for serializability and size.

Two important caveats:

1. **Snapshots are not durable business records.** An old snapshot can disappear when capacity limits are reached, when the conversation expires, or when the flow ends.
2. **Returning to a snapshot does not undo database changes.** If an earlier action already created an order or deducted inventory, restoring the previous UI state does not automatically roll back persisted side effects.

## 7. Configuring Execution Count and Snapshot Count

You can tune the storage policy using the Spring Web Flow configuration namespace:

```xml
<!-- Configuration snippet in a Spring application context declaring the webflow namespace -->
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="30" />
</webflow:flow-executor>
```

These are repository-related attributes on `FlowExecutor`, **not attributes written inside a flow definition file** such as `checkout-flow.xml`.

| Setting | Scope of Effect | Consequences to Understand |
| --- | --- | --- |
| `max-executions="5"` | Number of executions kept **per user session**, counted across multiple flow definitions | When the limit is exceeded, the oldest execution may be evicted |
| `max-execution-snapshots="30"` | Number of historical snapshots **per flow execution** | Caps memory used for history; older snapshots beyond the limit can no longer be restored |
| `max-execution-snapshots="0"` | Disables keeping historical snapshot copies | Does **not** disable saving the current execution completely; browser Back to an unretained snapshot key cannot be restored |
| `max-execution-snapshots="-1"` | Places no limit on snapshot count | Can consume significant resources for long flows or large models |

If using Java configuration extending `AbstractFlowConfiguration` with `getFlowExecutorBuilder(...)`, the equivalent example is:

```java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .setMaxFlowExecutions(5)
            .setMaxFlowExecutionSnapshots(30)
            .build();
}
```

The Java snippet above only illustrates building `FlowExecutor`; the `getFlowExecutorBuilder` method comes from the corresponding Web Flow configuration class, not a static method on `FlowExecutor`.

### How to Choose Limits?

Suppose a checkout flow has 5 view-states, and each execution holds an order draft with many items. If each user opens 8 tabs and each tab retains dozens of snapshots, session memory usage can grow substantially.

When choosing settings, consider:

- Do users need support for multiple parallel tabs/flows?
- Do they need browser Back across many steps, or are there explicit `back` events?
- Is the model in `flowScope`/`conversationScope` large or hard to serialize?
- How many concurrent user sessions must the system support?
- What business-level timeout/draft-recovery policy is needed?

There is no single number that works for every system. Measure session/snapshot size and test realistic usage scenarios before raising limits high.

## 8. End-to-End Example: Saving a Draft in the Flow, Persisting a Record on Confirmation

A service registration flow can be described as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="registrationService.newDraft()"
                  result="flowScope.registrationDraft" />
    </on-start>

    <view-state id="enterDetails"
                view="registration/details"
                model="registrationDraft">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="saveRegistration" />
    </view-state>

    <action-state id="saveRegistration">
        <evaluate expression="registrationService.save(registrationDraft)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The example assumes a `registrationService` bean with `newDraft()` creating the model and `save(...)` completing normally as an action. Logical views `registration/details` and `registration/review` must be resolved by your application's view configuration. A real application also needs to handle save exceptions, CSRF, authorization checks, and duplicate-save prevention.

Observed from the repository's perspective:

| Moment | State / Activity | Repository Must Support | Business Layer |
| --- | --- | --- | --- |
| Open form | `enterDetails` awaits user | Save execution with `registrationDraft` in flow scope | Not yet required to persist final registration |
| Click Next | Resume, bind/validate, reach `review` | Restore prior execution then re-save while still waiting | Draft data is carried forward |
| Click Back | Resume, return to `enterDetails` | Restore then save current state | Does not auto-reverse database writes |
| Click Confirm | Run `saveRegistration` | Restore waiting execution | `registrationService.save(...)` performs business persistence |
| Reach `completed` | Execution ends | Remove/invalidate execution and related snapshots | Saved registration must live independently of the flow |
| Click Cancel | Execution moves to `cancelled` | Remove finished execution | Handling of any externally saved drafts must be designed separately |

The key point: `flowScope.registrationDraft` is convenient for passing data across view-states, but when you require **recovery across expired sessions or when the user logs back in the next day**, you need a business-level draft store in a database or durable cache. The default repository does not provide that long-term durability.

## 9. Common Errors When Saving or Restoring Executions

### 9.1. User Leaves the Form Open Too Long

**Symptom:** the user clicks Next after a long delay and encounters a missing flow execution error.

**Possible causes:** session expired, conversation was released, execution was evicted due to `max-executions`, or the old key points to a snapshot that was not retained.

**How to handle:** identify the cause from safe exceptions/logs; show a session-expired message; provide a path to start a new flow or recover a draft saved in the business layer. Do not invent a new key to attach to an old execution.

### 9.2. Sending a Request with a Malformed Key

**Symptom:** the request cannot resume the flow because the `execution` value is invalid.

**Cause:** the key is missing, modified, truncated, or differs from the format accepted by the repository.

**How to handle:** use URLs generated by Web Flow, and verify forms/links submit the current execution key. Do not trust key input; avoid logging raw key values unnecessarily since keys are tied to user session state.

### 9.3. Syntactically Valid Key, but the Execution Is Gone

A key can parse successfully yet fail to look up an execution:

- The flow has completed and the repository removed the state.
- The user session was invalidated.
- The execution was too old and evicted from the managed list.
- The requested snapshot is no longer in history.

This is an **access/restoration error**, not necessarily a syntax error in the key. Recovery depends on the case; for a completed flow, redirect to a result page keyed by the saved order ID rather than allowing the confirm event to be re-submitted.

### 9.4. Serialization Fails When Saving a Snapshot

`DefaultFlowExecutionRepository` includes a snapshot mechanism; a standard snapshot implementation may rely on Java serialization. If a model in scope contains non-serializable objects or holds a large object graph, creating/restoring snapshots can fail or consume excessive memory.

Example of what should NOT be kept in flow scope:

```java
// Illustration of objects that should NOT be kept directly in flowScope:
class RegistrationDraft {
    InputStream uploadedFileStream; // live resource, hard to serialize safely
    java.sql.Connection connection; // infrastructure connection
}
```

Instead, keep only **essential, serializable data** or IDs to look up business data:

```java
import java.io.Serializable;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String name;
    private String email;
    private String attachmentId; // reference to file stored safely outside the flow

    // getters/setters and application validation
}
```

This is a model design recommendation; exact serialization requirements depend on the snapshot factory and repository implementation. Avoid storing open-session JPA entities, streams, connections, or service singletons in flow scope.

### 9.5. User Double-Clicks Confirm

The repository lock controls concurrent access to the execution, and removing the execution on completion invalidates the old key. However, **do not treat that as an exactly-once guarantee** for every side effect, especially if requests are retried or multiple paths call the service.

For payments/orders, the business service should use duplicate-prevention mechanisms such as a business idempotency key, unique constraint, or proper transaction handling. `FlowExecutionKey` is not an idempotency key for commercial transactions.

### 9.6. Multi-Node Server Deployment

If the repository/conversation is stored in the HTTP session on one node, a subsequent request hitting another node may not find the state unless proper session sharing/replication or sticky sessions are configured. Check:

- Request routing strategy across nodes.
- Session storage and replication mechanism in your deployment environment.
- Serializability of scoped objects.
- Timeout, failover, and rolling-upgrade policies while old executions are active.

Do not assume that using Spring Web Flow automatically creates a distributed repository with database-grade durability.

## 10. Distinguishing Execution Storage from Business Data Persistence

This is the most critical boundary when designing multi-step systems.

| Goal | Appropriate Place to Manage | Example |
| --- | --- | --- |
| Resume the state machine on a later request | `FlowExecutionRepository` | Currently at state `review` |
| Hold temporary data across multiple states | `flowScope` / `conversationScope` inside execution | Form being filled out |
| Remember UI history to support Back | Snapshot repository, if enabled | Return to form state at an earlier step |
| Persist an order after confirmation | Business service + database | Order number `ORD-1001` |
| Restore a draft the next day | Application-designed draft store | `draftId` linked to user account |
| Prevent duplicate orders/charges | Business constraints/transactions/idempotency | Payment request processed once per business key |

In other words, the repository holds **web conversation progress**, while the business database holds **confirmed truth**. Even with unlimited snapshot history enabled, the repository does not provide durable autosave or transaction recovery on its own.

## 11. Required Repository Test Scenarios

For the registration flow in section 8, the following cases verify that the system saves, restores, and removes state properly:

| Scenario | Action | Expected Result |
| --- | --- | --- |
| **Initial save** | Launch flow to `enterDetails` | Active execution exists, URL/key is available to continue |
| **Resume** | Submit Next with current key and valid data | Reaches `review`, draft data is preserved |
| **Re-render** | Submit invalid form data when validator exists | Remains at `enterDetails`, validation errors displayed |
| **Valid back** | Send Back event from `review` | Returns to `enterDetails`, data remains in `flowScope` |
| **Completion** | Send Confirm from `review` | Calls business save, flow ends, execution is invalidated |
| **Stale key after completion** | Re-submit URL of just-finished execution | Cannot resume old execution; application handles gracefully |
| **Cancel** | Send Cancel on the form | Flow ends, execution is no longer active |
| **Execution limit** | Create more executions than `max-executions` in one session | Oldest execution may be evicted, old key cannot resume |
| **Snapshot limit** | Return to a snapshot evicted from history | Cannot restore that point; appropriate message/recovery shown |
| **Session timeout** | Resume after session expires | Reports expiration and offers starting/recovering draft appropriately |
| **Concurrent requests** | Send events near-simultaneously for the same execution | No state overwrite from unsynchronized access; business layer prevents duplicates |

In Spring Web Flow, you can test flow logic with the flow test utilities to verify states/events and use MVC/HTTP integration tests to observe real execution key passing, session behavior, and restoration. **Unit testing state transitions alone does not prove session replication, serialization, or expiration work properly**; those scenarios require an appropriate integration environment.

When debugging, trace a minimal sequence of events:

```text
flowId → execution key (masked if needed) → current state
       → incoming event → lock/restore → transition
       → save or remove → HTTP result
```

These signals help distinguish business validation errors, transition configuration errors, key/session errors, and repository/snapshot errors. Avoid logging full sensitive form data, flow object graphs, or keys tied to user sessions.

## 12. Common Misconceptions to Avoid

**"The repository stores every flow definition in the system."** Incorrect. `FlowRegistry` manages flow definitions; the repository manages **active running executions**.

**"Saving an execution means the order is saved."** Incorrect. Flow drafts only help continue the journey; durable business persistence must be handled by services/databases.

**"The HTTP request stays running while the user views the form."** Incorrect. The render request has already completed; the execution resumes in a new request thanks to the repository.

**"`max-execution-snapshots=0` means the flow cannot be resumed."** Incorrect. This setting disables historical snapshots, not saving the current state between requests.

**"Enabling snapshots lets you undo any action."** Incorrect. Snapshots restore execution state; they do not roll back transactions or side effects already written to external systems.

**"If an old key was deleted, the repository recreates the flow at the old state."** Incorrect. An invalid key leads to a lookup/restoration error; launching a new flow is a separate flow path.

**"A repository lock is enough to prevent duplicate payments."** Incorrect. Locks manage execution access, whereas preventing duplicate business writes requires business-layer constraints and transactions.

## 13. Self-Check Questions

1. Why must a POST request with the `next` event include a flow execution identifier instead of just sending the state name `review`?
2. If `getFlowExecution(key)` throws an error after the user session expires, why shouldn't you try to forge a new `FlowExecutionKey` and attach it to the old draft?
3. In `FlowExecutionRepository` 3.x, which methods correspond to **save**, **restore**, **remove**, and **acquire lock**?
4. What two different things do `max-executions` and `max-execution-snapshots` limit?
5. Why can't browser Back to an old snapshot replace a business "refund/reverse payment" action?
6. If a user needs to finish a form the next day, which data belongs in the database and which data does the repository only use to continue the current session?

**Hint:** The repository manages the **lifecycle of a running execution**; the key identifies the execution to resume; `put/get/remove` operate on flow state; locks protect access; snapshots store past points when enabled; the business database manages data that must persist long-term.

## 14. Conclusion

`FlowExecutionRepository` is the infrastructure that allows Spring Web Flow to **pause a journey at a `view-state` without keeping an HTTP request open**, then resume accurately from saved state when the user interacts again. It has three core responsibilities:

1. **Save** active executions so subsequent requests can resume.
2. **Restore** executions by key and coordinate access locking when processing a new event.
3. **Remove** executions when the flow ends, releasing conversations/snapshots according to repository policy.

Understanding this boundary helps you design multi-step flows with sensible scope, session, subflow, validation, back-navigation, and error-recovery strategies—while avoiding the mistake of confusing temporary UI state with business data that requires durable persistence.

### References

- [Spring Web Flow 3.0.1 API — `FlowExecutionRepository`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html): method signatures and locking rules.
- [Spring Web Flow 3.0.0 Reference Guide — Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html): `max-executions`, `max-execution-snapshots`, and XML/Java examples.
- [Spring Web Flow 3.0.1 API — `DefaultFlowExecutionRepository`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html): default repository implementation and snapshot management.
- [Spring Web Flow 3.0.1 API — `SerializedFlowExecutionSnapshotFactory`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html): creating and restoring snapshots using Java serialization.
