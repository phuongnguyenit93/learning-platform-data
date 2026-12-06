# FlowExecutionRepository and Saving/Restoring State

In Spring Web Flow, a journey such as booking a room, registering an account, or checking out typically spans multiple screens. Users can enter data in one step, return to an earlier step, open another tab, or continue after a page transition. To handle these scenarios, the application must preserve the state of the flow run across HTTP requests.

`FlowExecutionRepository` handles managing and retrieving flow runs. The repository helps Spring Web Flow look up a `FlowExecution` from the execution key sent by the browser, save the new state after processing an event, and manage restorable snapshots. Understanding the repository's role helps you choose appropriate scopes, handle expired sessions, and avoid confusing navigation state with durable business data.

## 1. Distinguishing Flow Definition, Flow Execution, and Repository

These three concepts serve distinct roles:

| Component | Role | Example in a Checkout Workflow |
|---|---|---|
| `FlowDefinition` | Reusable structural description: states, events, transitions, subflows, and end states | Defines steps for choosing address, reviewing order, and confirming |
| `FlowExecution` | One specific run of a flow definition, with its own state and data | One user's checkout run with a specific shopping cart |
| `FlowExecutionRepository` | Saves, finds, and manages flow runs by execution key | Retrieves the checkout run when the user sends the `continue` event |

One flow definition can be run concurrently by many users. Each run has its own `FlowExecution`, so one person's state on the address step never mixes with another person's state.

An execution can contain one or more flow sessions when a flow invokes subflows. For example, the main checkout flow calls a shipping-address subflow. While the subflow is active, the execution preserves the parent flow's context so it can return to the right step once the subflow ends.

The repository does not decide which products a user is allowed to buy, does not replace business services, and does not itself define transitions. It provides the mechanism for `FlowExecutor` to retrieve and continue the right execution on an HTTP request.

## 2. Save and Restore Lifecycle of an Execution

When a user starts a flow, Spring Web Flow creates a new execution from the flow definition. When the execution pauses at a view state to display a page, the framework creates or updates storage metadata and supplies a `FlowExecutionKey`. The browser sends this key in the next request alongside the event triggered by the user.

Requests that resume a flow typically carry two key parameters:

- `_flowExecutionKey`: identifies the execution or snapshot to resume.
- `_eventId`: the name of the event emitted by the user, such as `continue`, `back`, or `confirm`.

General processing flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring MVC / FlowHandlerAdapter
    participant E as FlowExecutor
    participant R as FlowExecutionRepository
    participant F as FlowExecution

    B->>A: Request to start flow
    A->>E: Launch flow definition
    E->>F: Create execution
    E->>R: Save execution and generate key
    R-->>E: FlowExecutionKey
    E-->>B: Render view with key
    B->>A: Submit _flowExecutionKey and _eventId
    A->>E: Resume execution
    E->>R: Look up execution by key
    R-->>E: Execution / snapshot
    E->>F: Signal event and run transition
    E->>R: Save new state, issue next key
    E-->>B: Render next state
```

The lifecycle can be viewed in six steps:

1. **Launch:** `FlowExecutor` receives the flow ID and creates a new execution.
2. **Initial save:** the repository records the execution and generates a key so the next request can reference it.
3. **Resume:** the next request sends the key with an event; the repository parses the key and locates the corresponding execution.
4. **Process event:** `FlowExecutor` signals the event to the execution. The flow engine checks transitions, executes needed actions, and changes state if conditions match.
5. **Save new snapshot:** when the execution pauses awaiting the next interaction, the repository updates the state and issues a corresponding key.
6. **End:** when the flow reaches an end state, the execution completes and is cleaned up according to repository policy.

Method names and storage details depend on the implementation, yet the repository's core responsibilities remain managing executions, generating or parsing keys, retrieving executions, and removing executions when needed.

## 3. FlowExecutionKey and Snapshots

`FlowExecutionKey` is the identifier a request uses to reference a flow run or a restorable state version of that run. Applications should treat the key as an opaque value: pass it back to the framework intact, never parse its internal structure yourself, and never rely on a specific string format. Key encoding may depend on implementation and version.

A snapshot captures execution state at a point in time. When a user moves from entering an address to reviewing the order, the framework can save a new snapshot. If the browser navigates back and sends an older snapshot's key, the repository can restore the corresponding state, provided that snapshot is still retained.

This capability supports browser Back navigation and handling multiple views of a flow. However, snapshots have limits:

- Old snapshots may be evicted once the configured snapshot count is exceeded.
- A key can become invalid after the execution ends, the session expires, or stored data is cleared.
- Restoring a snapshot only restores navigation state and data held inside the execution. It does not automatically roll back a committed database transaction.
- Two concurrent requests using an old key can create race conditions. Applications must consider synchronization, event idempotency, and how the repository handles concurrent requests.

Therefore, never treat snapshots as a comprehensive versioning mechanism for business data. Snapshots exist to continue an interactive web journey.

## 4. What Data Is Kept in an Execution?

The repository stores the execution's state, including the current state, flow session contexts, and data in flow-lifecycle scopes. Choose scopes based on how long the data must survive:

| Scope | Lifecycle | Common Usage |
|---|---|---|
| `requestScope` | Within a single request | Temporary values used only while processing the current request |
| `flashScope` | Transfers data across event processing and the next render | Confirmation notice after a successful save |
| `viewScope` | While in a single view state | Form data for the current screen |
| `flowScope` | Throughout the entire flow session | Order draft in a checkout flow |
| `conversationScope` | Within the conversation, spanning parent flow and subflows | Context shared between parent flow and subflows |

`requestScope` suits only short-lived per-request data. View- or flow-bound scopes may need to be retained so the execution can resume on later requests. When a subflow ends, data in the subflow's scope has its own lifecycle; data placed in conversation scope can be shared across the conversation.

For instance, a checkout flow can keep the cart ID and selected address in `flowScope`:

```xml
<view-state id="shipping" model="checkoutForm">
    <transition on="continue" to="review" />
</view-state>

<view-state id="review">
    <transition on="confirm" to="complete" />
</view-state>
```

In this example, `checkoutForm` is the model for view binding. Values that must travel across multiple states should be placed in a scope with an appropriate lifecycle rather than assuming a local variable from one request automatically survives into the next.

Do not place your application's entire object graph into flow scope. Prefer storing small values needed for navigation, such as `cartId`, `selectedAddressId`, or a compact draft. When fresh business data is needed, call a service to load from the database by ID. Avoid holding request-bound objects or open resources such as `HttpServletRequest`, responses, streams, threads, connections, or transactions.

Serialization requirements depend on the repository and deployment environment. With a configuration storing executions in the HTTP session, a single-node application may keep objects in session memory. However, if sessions are passivated, replicated across nodes, or the repository serializes snapshots, stored objects must satisfy that mechanism's serialization requirements. Verify real deployment conditions rather than assuming every Java object restores safely.

## 5. Configuring the Repository

In Spring Web Flow XML configuration, the repository is declared inside the flow executor. The following example configures the maximum number of snapshots retained per execution:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-execution-snapshots="10" />
</webflow:flow-executor>
```

The value `10` is only an example illustrating configuration. When choosing a snapshot limit, weigh how many steps back users may navigate, concurrent executions, and memory budget. Keeping too few snapshots prevents the Back button from restoring older steps; keeping too many increases data size in the session or storage backend.

In typical default configurations, executions and snapshots are managed alongside the HTTP session. That is convenient for traditional MVC applications, yet state can be lost when the session expires or is cleared. If the application requires multi-node failover, configure session replication or a repository suited to the deployment architecture, and verify serialization and compatibility across application versions.

A custom repository can fit when an application needs distributed storage or custom execution management policies. In that case, the implementation must fully handle key generation, accurate execution/snapshot lookup, state updates, expired execution cleanup, and concurrent access scenarios. Do not write a custom repository merely to store a few extra business fields; such data usually belongs to services and the database.

## 6. Example: Resuming a Checkout Flow

Suppose a user starts the `checkout` flow, chooses a shipping address, and advances to the order review screen. The flow stores `cartId` and `selectedAddressId` in flow-scoped data. When the review screen renders, the browser receives the current execution key.

| Time | Request or Action | State to Preserve |
|---|---|---|
| T0 | Start `checkout` flow | New execution at address-selection state |
| T1 | Select address and send `continue` event | `cartId`, `selectedAddressId`; state transitions to review |
| T2 | Reload review screen with current key | Repository retrieves execution currently at review state |
| T3 | Navigate back to previous snapshot, if still retained | Execution is restored to address-selection state |
| T4 | Send `confirm` event | Service confirms order; flow moves to end state |

When handling the `confirm` event, the service should re-check the cart, prices, inventory, and user permissions from authoritative business data sources. Values restored from a snapshot may be stale. Never treat `selectedAddressId` or values shown on an earlier screen as proof that the current transaction is still valid.

If the user clicks confirm twice, or the browser resends the request after a network error, the service needs duplicate-processing protection, such as a business lock or idempotency key. The repository manages the execution lifecycle; it does not guarantee that payment or order creation runs only once.

## 7. Common Restoration Scenarios

### Expired Session or Execution No Longer Exists

A user leaves a page idle for too long and then sends an event. The session may have expired, the execution may have been evicted, or the key may no longer be recognized by the repository. The application should route the user to a session-expired notice and guide them to restart the flow. Never reconstruct an execution solely from browser-submitted form fields, because those fields do not prove prior state.

### Old Snapshot Was Evicted

A user navigates back too many steps, and the matching snapshot has fallen outside the storage limit. In that case, you cannot assume the repository will restore the old state. Pick an appropriate snapshot limit and design the experience for invalid/expired old keys.

### Deployment or Node Failover

If executions reside in one node's local HTTP session, subsequent requests hitting another node may not find the execution. Sticky sessions help keep requests on the same node but do not themselves provide failover. For multi-node environments, evaluate session replication or shared storage; also verify that objects inside executions are serializable and readable by the running code version.

### Stale Data Inside a Snapshot

A snapshot can contain earlier selections or drafts. Before critical actions, reload authoritative business data and verify current conditions. For example, product prices or stock levels may have changed since the user opened the review screen.

### Concurrent Requests or Event Resubmission

Multiple tabs can run separate executions; even a single tab can produce duplicate requests due to double clicks or network retries. Never share mutable objects across executions without explicit synchronization. For actions mutating business data, design services to be idempotent and enforce transactions at the business layer.

## 8. Testing Saving and Restoring

Testing only that transitions reach the right state is not enough. You must test the execution lifecycle and data across multiple requests. An integration test suite should cover:

1. **Flow launch:** launch the flow and verify the execution can be resumed using the issued key.
2. **Multi-step progression:** send an event from the first state, continue in a new request, and verify both state and required data persist.
3. **Snapshot restoration:** submit an earlier snapshot's key while still valid and verify the expected state is restored.
4. **Invalid keys:** send a bogus key, expired key, or key from an ended execution; verify the application handles the error cleanly.
5. **Snapshot limits:** test behavior when the number of snapshots exceeds the configured limit.
6. **Multiple executions:** open two independent flows and verify their data never mixes.
7. **Serialization and failover:** if required by the deployment environment, test passivation, replication, or reading executions from another node.
8. **Duplicate events:** resend the confirm event and verify business logic does not create an order or charge twice.

In tests, inspect the current state, retained scope data, and service-layer outcomes. Logging or a `FlowExecutionListener` can help trace execution start, state transitions, completion, and errors. Log only necessary identifiers; avoid logging full form data, personal details, or sensitive contents.

## 9. Design Principles

- Pick scopes according to the actual data lifecycle. Data used for one request belongs in request scope; data spanning multiple states belongs in flow scope or conversation scope depending on sharing boundaries.
- Keep executions lean. Store IDs and minimal drafts, then query business data via services.
- Treat the execution key as a framework-managed reference token. Never alter its format or use the key as an authorization mechanism.
- Choose snapshot limits based on user journeys and memory budgets.
- Handle expired sessions, invalid keys, and evicted snapshots with a clear, understandable user experience.
- Keep transactions and business rules in services/databases. Restoring a flow never undoes committed side effects.
- For multi-node deployments, define clearly where executions are stored, how sessions synchronize, and serialization requirements.
- Test multi-request flows, multiple tabs, duplicate events, and snapshot restoration rather than testing only a single form submission.

`FlowExecutionRepository` is the infrastructure layer enabling Spring Web Flow to continue a multi-step journey across HTTP request boundaries. By separating execution state from business data, managing scopes by lifecycle, and preparing for missing sessions or snapshots, your application achieves stable and testable navigation flows.
