# Flow Definition and Flow Execution

## 1. Two Foundational Concepts of Spring Web Flow

**Spring Web Flow (SWF)** organizes a multi-step web journey into **states**, **events**, and **transitions**. A journey such as account registration, ticket booking, application filing, or checkout does not finish after a single HTTP request: the user views a screen, submits a form, goes back to edit data, and continues in another request.

To express and operate that journey, Web Flow distinguishes two objects:

- **Flow definition:** the description of *how the journey can unfold*, including states, transitions, events, actions, input/output, subflows, and related rules.
- **Flow execution:** *a specific running journey*, with its current state, entered data, context, and history/snapshots managed according to the repository mechanism.

A single `checkout` definition can serve thousands of customers. Each time a customer begins a new checkout journey, the application needs a separate execution so that customers' data and progress are never mixed.

Think of **a flow definition as a route map**, and **a flow execution as a trip currently traveling on that map**. The map specifies valid turns; the trip knows the current position and what the traveler has chosen. One map can serve many independent trips.

| Question | Flow definition answers | Flow execution answers |
|---|---|---|
| Which steps exist? | `cart`, `shipping`, `review`, `done` | The user is currently at `shipping` |
| Where does `next` from `cart` go? | Rule `cart --next--> shipping` | Whether the event was received and transitioned successfully |
| What data is needed to launch? | `<input name="orderId" .../>` declaration | This run's specific `orderId` value |
| What form data exists? | Model type/expression and binding rules | Selected and entered data in scope |
| Can it call a child flow? | `subflow-state` and input/output mapping | Active or completed child flow session |
| Is it finished yet? | `end-state` definition | Whether this execution has ended or is still awaiting the next request |

**Key point:** a definition is shared configuration; an execution is per-run runtime state. Modifying a definition does not automatically alter the structure of all old stored executions.

## 2. What Is a Flow Definition?

In the Web Flow API, `org.springframework.webflow.definition.FlowDefinition` represents a flow definition built by the engine. With the common XML configuration approach, the application has a definition file such as `checkout.xml`. `FlowDefinitionRegistry` holds/provides definitions by ID so the executor can locate the flow to launch.

A flow definition typically consists of:

1. **Flow ID:** for example `checkout`, used when launching or referencing from a subflow.
2. **Input contract:** values the flow needs when starting, such as `orderId`.
3. **Start state:** the entry point when the flow is launched.
4. **States:** points that execute actions, evaluate decisions, display views, invoke subflows, or terminate.
5. **Transitions:** which event/condition leads from one state to another.
6. **Actions:** operations invoked on start, state entry, render, or business processing.
7. **Output/end states:** outcomes the flow publishes upon completion.
8. **Additional configuration:** exception handlers, security, attributes, or inheritance if the application needs them.

Example of a minimal `checkout` flow definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="cart">

    <input name="orderId" type="long" required="true" />

    <view-state id="cart">
        <transition on="next" to="shipping" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="shipping">
        <transition on="back" to="cart" />
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="shipping" />
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The XML file describes the valid paths and **does not yet contain any user's state**. The views `cart`, `shipping`, and `review` must be mapped by the application's view resolver to actual templates; the example omits form models, validation, and order-creation actions to focus on the flow model. In a real system, never treat the `confirm` event alone as proof that payment or order placement succeeded: an action/service must verify business completion before transitioning to `completed`.

Corresponding flow diagram:

```mermaid
stateDiagram-v2
    [*] --> cart
    cart --> shipping: next
    shipping --> cart: back
    shipping --> review: next
    review --> shipping: back
    review --> completed: confirm
    cart --> cancelled: cancel
    shipping --> cancelled: cancel
    review --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

A flow definition is built from configuration (e.g., XML) and used as engine metadata. The concrete representation may be XML or Java configuration depending on version/project; the essence of a **navigation definition** remains the same.

## 3. What Is a Flow Execution?

An `org.springframework.webflow.execution.FlowExecution` is the runtime object representing **a single active run of a flow**. It links to the flow definition being used, holds the execution context, knows the active state, and lets the engine react to events.

Suppose two people start `checkout` at the same time:

| Detail | Customer A | Customer B |
|---|---|---|
| Definition | `checkout` | `checkout` |
| Execution | Checkout run A | Checkout run B |
| Input `orderId` | `101` | `205` |
| Current state | `review` | `cart` |
| Chosen shipping method | `express` | Not yet chosen |
| Next event | `confirm` or `back` | `next` |

Both executions use **the same definition**, yet their progress and data are isolated. A `back` action in A does not send B backward. A finishing does not make the `checkout` definition disappear; B can still continue their own journey.

For each run, Web Flow must manage at least the meaningful information below:

- The root flow chosen at launch.
- The active state and `FlowSession`s if currently inside a subflow.
- Scopes holding the run's data according to lifecycle.
- Event processing results and pause/resume status.
- Information supporting saving/restoring the execution per repository.

An execution **is not an HTTP request**. One execution can span many different requests, sometimes minutes apart. Nor is an execution **an HTTP session**: a single HTTP session can contain multiple active flow executions.

## 4. One Definition, Many Executions: Timeline Example

```mermaid
flowchart TD
    D["FlowDefinition: checkout"] --> EA["Execution A"]
    D --> EB["Execution B"]
    D --> EC["Execution C"]
    EA --> A1["cart → shipping → review → completed"]
    EB --> B1["cart → cancelled"]
    EC --> C1["cart → shipping (paused)"]
```

Example trace of three users:

```text
Definition checkout:
  cart --next--> shipping --next--> review --confirm--> completed

Execution A:
  t0: launch checkout(orderId=101)
  t1: cart
  t2: event next     -> shipping
  t3: event next     -> review
  t4: event confirm  -> completed (ended)

Execution B:
  t0: launch checkout(orderId=205)
  t1: cart
  t2: event cancel   -> cancelled (ended)

Execution C:
  t0: launch checkout(orderId=307)
  t1: cart
  t2: event next     -> shipping
  t3: waiting for user to enter address (execution not ended)
```

The definition remains `checkout` in all three cases. What differs is the execution, input data, received events, current state, and final outcome.

When the definition changes—for example adding `discount` between `shipping` and `review`—**new launches** will use the new configuration after the application reloads/deploys the definition. For paused executions, whether resuming remains compatible depends on state storage configuration, deployment setup, and how the definition changed; test before rolling out.

## 5. Flow Session: An Easily Confused Intermediate Layer

Spring Web Flow also has `org.springframework.webflow.execution.FlowSession`. When an execution enters a flow definition, the engine manages a flow session for that entry into the flow. When a parent flow calls a **subflow**, the engine can create a child flow session within the **same execution**.

For example, `checkout` calls `payment` at state `takePayment`:

```text
FlowExecution #A
└── FlowSession: checkout
    ├── state review
    └── state takePayment
        └── FlowSession: payment
            ├── state enterCard
            └── state authorize

payment ends with outcome=paid
→ returns to FlowSession checkout
→ checkout transitions to end-state completed
```

Three names to distinguish:

| Name | Represents | Created anew when calling a subflow? |
|---|---|---|
| `FlowDefinition` | Blueprint of a flow | No; engine looks up the subflow's definition |
| `FlowExecution` | Run of the entire journey | Typically remains the current execution |
| `FlowSession` | One entry into a flow definition within an execution | Yes; the subflow gets its own session |

`flowScope` is tied to the active **flow session**. Meanwhile, `conversationScope` is typically used for data that needs to persist across the conversation through subflow calls. This is why the parent flow's `flowScope` should not be treated as the subflow's `flowScope`; data must be passed intentionally using `<input>` and returned via outputs/outcomes.

**Counting sessions is not counting executions:** one execution can sequentially or repeatedly enter multiple subflows, making the number of sessions greater than one.

## 6. HTTP Request, FlowExecutor, and Execution Lifecycle

In standard Spring MVC integration, the browser sends an HTTP request to the application; `FlowHandlerMapping`/`FlowHandlerAdapter` routes the request to `FlowExecutor`. The executor coordinates launching a new flow, resuming a waiting flow, or re-rendering the current flow.

### 6.1. First Request: Launching an Execution

For example, the user opens:

```text
GET /checkout?orderId=101
```

In the matching MVC configuration, the executor locates the `checkout` definition, receives an input map with `orderId`, creates an execution, enters `start-state="cart"`, and renders the screen. This is a single request, yet it creates an execution instance that can outlive that request.

### 6.2. Next Request: Resuming an Execution

When the user clicks Next on `cart`, the request typically carries execution-locating info and an event. An illustrative URL (exact syntax depends on integration/configuration):

```text
POST /checkout?execution=e1s1

_eventId=next
```

The engine uses the execution key to retrieve the matching execution, processes `next` according to the current state's transitions, moves to `shipping`, and saves/returns the context needed for the next interaction.

**The value `e1s1` is only a familiar example in some implementations**, not a guaranteed key format for every application. The execution key can change per snapshot/request. Never parse or fabricate keys yourself to identify users or orders.

### 6.3. Request Ending an Execution

When transitioning to an `end-state` of the root flow, the execution terminates. The repository may release related execution/snapshots per its policy. At that point, attempting to reuse an old key can result in an expired/non-existent execution error; never treat that error as a valid event to advance a finished flow.

Lifecycle diagram:

```mermaid
sequenceDiagram
    actor User as User
    participant MVC as Spring MVC
    participant Executor as FlowExecutor
    participant Repo as FlowExecutionRepository
    User->>MVC: GET /checkout?orderId=101
    MVC->>Executor: launch checkout
    Executor->>Repo: register/save execution
    Executor-->>MVC: result to render cart
    MVC-->>User: cart + continuation info
    User->>MVC: POST event next + execution key
    MVC->>Executor: resume execution
    Executor->>Repo: retrieve execution
    Repo-->>Executor: execution at cart
    Executor->>Executor: handle event, move to shipping
    Executor->>Repo: save new state
    Executor-->>User: shipping
    User->>MVC: next event...
```

This is a **logical** diagram: exact timing of `put/get` on the repository, `pause`, rendering, and adapters depends on the execution path and version. There is no guarantee that **every** HTTP request creates a new object or serializes the entire execution according to a fixed diagram.

## 7. Technical Components Around Definition and Execution

| Component | Role |
|---|---|
| `FlowDefinition` | API describing a flow |
| `FlowDefinitionRegistry` | Registers/looks up definitions by ID |
| `FlowExecutor` | API gateway to launch, resume/refresh executions |
| `FlowExecution` | Runtime object handling states/events for one run |
| `FlowSession` | Session of the root flow or a subflow within an execution |
| `RequestContext` | Context of a single request while the engine processes an execution |
| `FlowExecutionRepository` | Stores/restores or manages executions by key |
| `FlowExecutionKey` | Identifier used to retrieve an execution per repository mechanism |
| `FlowHandlerMapping` / `FlowHandlerAdapter` | Connects Spring MVC requests with Web Flow |

A flow XML file sitting alone on disk **is not yet an execution**. Likewise, a declared `FlowExecutor` Spring bean that is not wired to the proper MVC adapter does not ensure requests enter the desired flow.

### 7.1. View from the Java API

The `FlowExecutor` API in SWF 2.x exposes operations with the following semantics:

```java
// Illustrative signatures of FlowExecutor in the SWF 2.x branch:
FlowExecutionResult launchExecution(
        String flowId,
        MutableAttributeMap<?> input,
        ExternalContext context);

FlowExecutionResult resumeExecution(
        String flowExecutionKey,
        String eventId,
        ExternalContext context);
```

These types come from the corresponding Web Flow package, such as `org.springframework.webflow.executor.FlowExecutor`. `ExternalContext` is supplied by the integration layer, so do not instantiate it haphazardly inside a controller. The example highlights **two distinct operations**: `launchExecution` picks a definition by flow ID to start a new run; `resumeExecution` picks an existing run by execution key and processes an event.

While an execution is active, the engine does not need to "re-run XML from the beginning" on every request; it operates based on the current state and defined rules.

## 8. Scope: Definition Knows Where to Place Data, Execution Holds Values

In flow XML, you can declare an action that puts data into `flowScope`:

```xml
<input name="orderId" type="long" required="true" />

<on-start>
    <evaluate expression="checkoutService.loadDraft(orderId)"
              result="flowScope.checkoutDraft" />
</on-start>
```

The **definition** expresses that when starting a flow session, the engine calls `checkoutService.loadDraft(orderId)` and places the result in `flowScope.checkoutDraft`. Customer A's **execution** can hold draft A, while B's execution holds draft B.

Commonly used scopes:

| Scope | Approximate lifecycle | Example |
|---|---|---|
| `requestScope` | Within a single request turn | Temporary lookup result for rendering |
| `flashScope` | Short-lived across an interaction/render cycle | "Saved" notification |
| `viewScope` | Within the current `view-state` | Form model for a screen |
| `flowScope` | Within the corresponding flow session | Multi-step selections |
| `conversationScope` | Within the execution's conversation, shared across subflows | Metadata genuinely needed across multiple flow sessions |

**Do not store per-user data in a mutable field on a Spring singleton service** and mistake it for `flowScope`. A service is a shared component; SWF scopes have dedicated lifecycles managed by the execution. A large object graph in `flowScope` can also increase the cost of saving/restoring executions; store compact DTOs or IDs and load business data at the right time.

## 9. A Flow Definition Is Not a Controller, Route, or URL

When writing a standard Spring MVC application, a controller routes each request to a view or service. With SWF, a definition groups a **multi-request journey** into a state machine.

Comparison:

| Plain Spring MVC controller | Spring Web Flow |
|---|---|
| Request enters handler by URL/method | Request is routed to `FlowExecutor` and an execution |
| Controller decides to return a view/redirect | State and event/transition decide the path |
| Multi-step state usually must be organized manually | Execution and scopes support state across steps |
| Controller bean is typically shared across requests | Definition is shared; execution is isolated per run |
| URL/method may be the main routing condition | Events `next`, `back`, `cancel` transition state |

SWF still **integrates with Spring MVC**, and controllers/services can participate in business processing. A flow definition is not a URL; `checkout` is a flow ID, and `/checkout` only becomes a URL when the application's mapping is configured accordingly.

## 10. What Happens When Opening Two Tabs or Starting Over?

Suppose a logged-in user opens two tabs:

- Tab 1 starts `checkout(orderId=101)`.
- Tab 2 starts `checkout(orderId=205)`.

When the two tabs **launch separately**, we get two executions, even though they may share an HTTP session. Each tab keeps its own state if the frontend submits the matching key. However, if the user duplicates a tab or tab 1's continuation URL, both tabs may **refer to the same execution/snapshot**, depending on how the repository and browser history behave.

Therefore:

1. Never treat "each tab is definitely one execution" as an absolute rule.
2. Never use `HttpSession.getId()` alone to distinguish flow executions.
3. Never store "current checkout" in a shared session attribute if multiple independent executions are needed.
4. Test stale execution keys, two concurrent requests, refresh, and the Back button.
5. For critical business operations like placing orders/payments, services must enforce idempotency and transactions, not rely solely on reaching the `completed` state.

The goal is for each request to find the right execution or report a clear recovery error. **The definition does not automatically solve users opening multiple tabs**; the repository and key generation behavior are the parts that must be tested.

## 11. How Do Execution State and Events Relate?

The definition states clearly which events have valid transitions in each state. The execution knows the current state, so it can determine where that event can go.

Given the definition:

```text
cart:
  next   -> shipping
  cancel -> cancelled

shipping:
  back   -> cart
  next   -> review
  cancel -> cancelled

review:
  back    -> shipping
  confirm -> completed
  cancel  -> cancelled
```

If an execution is in `cart` and receives `next`, it can transition to `shipping`. If it is also in `cart` and receives `confirm`, this definition **has no `confirm` transition at `cart`**. You cannot conclude "`confirm` will jump straight to `completed`"; how an unaccepted event is handled depends on the engine/config/error handling.

A transition can also have a guard/condition, and an action can emit outcome events like `success` or `error`. Thus the same definition and the same event in two executions can still take different paths when **the two executions' data differ** or the condition evaluates differently.

## 12. Ending a Flow: Definition's End-State and Execution's Outcome

`end-state` is an element belonging to the **definition**. When an execution reaches an `end-state` of the root flow, that execution ends.

Example:

```xml
<end-state id="completed" />
<end-state id="cancelled" />
```

These two states define the possible outcome types. Execution A can end with `completed`, execution B with `cancelled`. Neither alters the definition.

If it is an `end-state` of a **subflow**, the engine ends the subflow's `FlowSession` and returns the outcome/output to the parent flow; the root execution can **continue**. Do not count every subflow completion as ending the entire journey.

Status table:

| Runtime event | Correct conclusion |
|---|---|
| Just rendered `review` | Execution is paused/continuing, not finished |
| `payment` subflow reached `paid` | `payment` session ended; parent flow may continue |
| Root flow reached `completed` | Root execution ended with the designed success outcome |
| Root flow reached `cancelled` | Root execution ended with the cancel outcome |
| HTTP request returned `200 OK` | Confirms HTTP response only; does not prove flow finished |
| User closed browser | Does not guarantee immediate execution cleanup; depends on repository and expiry |

## 13. Repository, Snapshots, and Execution Key

A run spanning multiple HTTP requests must be **retained** between interaction turns. `FlowExecutionRepository` is the abstraction responsible for managing persistable and restorable state; `FlowExecutionKey` is the key the integration layer uses to locate the run.

Conceptual model:

```text
Browser (continuation key)
        |
        v
FlowHandlerAdapter / FlowExecutor
        |
        v
FlowExecutionRepository
        |
        +-- execution A: checkout @ review
        +-- execution B: checkout @ shipping
        +-- execution C: registration @ enterProfile
```

Implementation details vary by version/configuration:

- The repository may store executions in session memory, create snapshots, or integrate another storage mechanism per application design.
- The number of executions and snapshots may be capped to avoid unbounded memory growth.
- When a user sends an old key, the execution may already have ended, expired, or its corresponding snapshot may no longer exist.
- Snapshotting/restoring can involve serialization, object graph copying, and post-deploy data compatibility; an unsuitable object stored in scope can cause save/restore to fail.

**Do not confuse `FlowDefinitionRegistry` with `FlowExecutionRepository`:** the registry looks up **blueprints** by ID, while the repository looks up **runs** by execution key. These are two independent responsibilities.

### 13.1. How Do Flow ID and Execution Key Differ?

| | Flow ID | Execution key |
|---|---|---|
| Example | `checkout` | `e1s1` *(illustrative only)* |
| Represents | Definition | Execution/snapshot per repository |
| Purpose | Launch a new flow or reference a definition/subflow | Resume or refresh an existing run |
| Managed by | Registry/configuration | Execution repository |
| Shared across users? | Multiple users can run the same flow ID | Must not use key to assume identity or permissions |
| Stable across interactions? | Usually stable per configuration | Not guaranteed; may change per snapshot |

An execution key **does not replace access control**. If an application uses execution keys in URLs or forms, protect the session, enforce CSRF according to your architecture, and check authorization in services for sensitive operations.

## 14. Tests That Help Distinguish Definition from Execution

Set up the minimal `checkout` flow from Section 2, then create these scenarios:

| Scenario | How to execute | What to verify |
|---|---|---|
| One definition, two executions | Launch `checkout` twice with two `orderId`s | Two executions keep independent progress |
| Multiple requests, one execution | On one execution, send `next` twice | Reaches `review` per state machine |
| Invalid event for state | Send `confirm` while in `cart` | Must not count as valid completion |
| Step back | Send `back` in `shipping` | Returns to `cart` within the same execution |
| End root flow | Send `cancel` in `review` | Execution ends with `cancelled` |
| Call subflow | Checkout invokes `payment` | Child flow session created, no new root execution created |
| Return after expiration | Use an old continuation key | System handles expired/stale execution clearly |
| Two tabs | Launch independently then clone one tab's URL | Distinguish two executions and shared-key case |
| Definition change with old execution | Deploy an added state while an execution is paused | Verify resume compatibility, snapshots, and recovery |

If using `spring-webflow-test`, you can assert the current state after an event and the end-state outcome. With Spring MVC integration tests, go through the same `FlowExecutor`, registry, and repository that the application uses. Tests that only parse XML are insufficient to confirm an execution actually traverses states as expected.

### 14.1. Short Exercise

Given the definition:

```text
start=choose
choose --next--> review
review --back--> choose
review --submit--> done
choose --cancel--> cancelled
review --cancel--> cancelled
```

Three users run:

- A: `choose → review → choose` and is waiting.
- B: `choose → review → done`.
- C: `choose → cancelled`.

Answer: **how many flow definitions**, **how many flow executions were created**, which execution is still active, and when branch A invokes a `verifyIdentity` subflow, what runtime object must be added?

Answer: **1 definition**, **3 executions**; A is still active, while B and C have finished. When A calls the subflow, a **new `FlowSession`** is needed for `verifyIdentity` inside A's execution. The definition of `verifyIdentity` is another definition looked up to run the subflow; if that definition is counted in the design set, the system's total number of definitions increases to two.

## 15. Common Misconceptions

**"Every request is a flow execution."** False in multi-step journeys. The first request creates an execution; subsequent requests can continue the same run.

**"FlowDefinition holds the user's form data."** False. The definition states the structure; runtime data lives in the execution/scopes, not in a shared XML file.

**"One HTTP session has only one execution."** Incorrect. A user can launch multiple independent flows within the same HTTP session.

**"Calling a subflow creates a new execution."** Not by default. It usually creates a child `FlowSession` within the current execution.

**"Ending a subflow means checkout is complete."** False. The parent flow may still need confirmation, order persistence, or result handling.

**"Having an execution key grants permission to edit the order."** False. An execution key exists to resume the run, not to replace authentication/authorization.

**"The Back button definitely returns to the previous state."** Behavior depends on history, snapshots, repository configuration, and flow logic. Browser Back may return to an old URL/response whose execution is no longer valid.

**"Updating XML safely replaces every old execution."** You cannot assume that. You must test resuming executions saved under a previous version on the new version.

## 16. What Decisions to Make When Designing a Real Flow

Before building a Web Flow journey, define the **map of states/events/transitions**; this is the responsibility of the flow definition. Next determine **which data each execution must keep across steps**, meaning the model's scope and lifecycle. For example, in order placement:

1. Define states `cart`, `shipping`, `review`, and outcomes `completed`/`cancelled`.
2. Specify which states allow `next`, `back`, and `confirm`.
3. Declare minimal inputs such as `orderId` and mandatory business checks.
4. Pick `flowScope` for compact drafts needed across steps; pick `viewScope`/`requestScope` for shorter-lived data.
5. When calling `payment`, pass explicit input/output rather than relying on two flows implicitly sharing all state.
6. Design handling for expired executions, stale keys, refresh, multiple tabs, and retries.
7. Ensure business actions are idempotent and check permissions, independent of the URL or currently displayed state.

### Key Takeaway

**A flow definition answers "how is the journey allowed to unfold"; a flow execution answers "where is this journey instance right now and what data does it hold."** A flow session lets an execution enter the root flow or a subflow. The registry manages definitions; the repository manages executions; the execution key is used to resume the run. Understanding this distinction helps you read Web Flow configs accurately, test state transitions properly, and avoid mixing data across users.

### References

- [Spring Web Flow 2.5.x — Reference Manual](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/) — flow, state, event, transition, scope, and lifecycle definitions.
- [Spring Web Flow 2.5.x — FlowDefinition API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/definition/FlowDefinition.html) — flow definition contract.
- [Spring Web Flow 2.5.x — FlowExecution API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecution.html) — runtime execution object.
- [Spring Web Flow 2.5.x — FlowExecutor API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/executor/FlowExecutor.html) — launching/resuming executions.
- [Spring Web Flow 2.5.x — FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html) — saving and restoring executions.
