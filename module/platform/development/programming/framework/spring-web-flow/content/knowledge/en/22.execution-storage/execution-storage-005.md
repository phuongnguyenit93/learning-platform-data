# `DefaultFlowExecutionRepository` and the Snapshot Mechanism

## 1. Why Does Spring Web Flow Need a Repository?

In **Spring Web Flow (SWF)**, a flow execution can span multiple HTTP requests. A user opens the cart page, submits the shipping form, reviews the order, clicks Back to edit, and continues. Once the first response finishes, the application must still retain the execution's state so the next request resumes at the right step.

That state-management responsibility belongs to **`FlowExecutionRepository`**. The repository is responsible for saving, looking up, restoring, and removing the `FlowExecution` instances created by `FlowExecutor`. Each execution is identified by a unique `FlowExecutionKey` inside the repository.

In typical Web Flow configurations, `DefaultFlowExecutionRepository` fulfills this role by managing a conversation for the execution and creating **snapshots** of the execution state. Snapshots allow restoring an earlier state checkpoint, supporting browser Back and resuming the flow from a saved point.

Consider an ordering journey:

```text
checkout
  cart
    └─ next → shipping
                  └─ next → review
                                  ├─ back → shipping
                                  └─ confirm → completed
```

If the user is at `review`, the repository must locate the right execution and state matching the execution key sent in the request. When the user returns to the `shipping` checkpoint, the earlier snapshot can be restored to continue from that step.

**The repository does not define the state machine.** Flow definitions describe states and transitions; the repository manages the runtime state of individual executions.

## 2. Three Components to Distinguish

Web Flow's execution storage mechanism consists of three main roles:

| Component | Responsibility | Question It Answers |
|---|---|---|
| `FlowExecutionRepository` | API for saving, looking up, restoring, and removing executions | Which execution corresponds to this key? |
| `ConversationManager` | Manages the conversations holding executions/snapshots | In what storage area is the state held? |
| `FlowExecutionSnapshotFactory` | Creates snapshots and restores an execution from a snapshot | How is a state snapshot copied? |

`DefaultFlowExecutionRepository` combines `ConversationManager` with `FlowExecutionSnapshotFactory`. It begins a conversation when an execution is assigned a persistent key, manages the snapshot group, ends the conversation when the execution finishes, and invalidates associated snapshots upon completion.

Overview diagram:

```mermaid
flowchart TD
    A["FlowExecutor"] --> B["FlowExecutionRepository"]
    B --> C["ConversationManager"]
    B --> D["FlowExecutionSnapshotFactory"]
    C --> E["Conversation"]
    E --> F["Execution snapshot group"]
    D --> G["Create snapshot"]
    D --> H["Restore FlowExecution"]
    F --> G
    F --> H
    H --> I["FlowExecution continues processing"]
```

Do not equate the three components: the repository is the execution management gateway; the conversation manager decides where conversations are stored; the snapshot factory decides how state captures are created.

## 3. How Does `DefaultFlowExecutionRepository` Work?

`org.springframework.webflow.execution.repository.impl.DefaultFlowExecutionRepository` is the default repository implementation in Spring Web Flow 2.5.x. It inherits snapshot support from `AbstractSnapshottingFlowExecutionRepository` and delegates active conversation management to a `ConversationManager`.

Its primary tasks:

1. **Begin conversation:** when a `FlowExecution` is assigned a persistent key, the repository opens a new conversation. The conversation has its own ID, which becomes part of the execution key.
2. **Create snapshot:** the repository asks `FlowExecutionSnapshotFactory` to capture the execution state at save checkpoints.
3. **Look up and restore:** given a key, the repository locates the matching conversation/snapshot and uses the factory to restore a resumable `FlowExecution`.
4. **Manage history:** the repository retains snapshots within configured limits to support going back to earlier checkpoints.
5. **End conversation:** when the flow execution finishes, the repository ends the conversation and deletes the execution along with its associated snapshots.

The final point is operationally significant: after a logical flow execution completes, its snapshots are invalidated. This frees resources and reduces the risk of an old request re-submitting a continuation key to execute an action a second time.

### 3.1. A Repository Is Not a Database by Default

The name `Repository` easily misleads readers into assuming data is always written to a database. In reality, `DefaultFlowExecutionRepository` delegates to a `ConversationManager`; physical storage depends on the manager implementation.

In standard web setups, `SessionBindingConversationManager` keeps conversations inside the HTTP session's attribute map. When the HTTP session expires, the conversation container attached to it expires too. If the application uses a session store, session replication, or distributed session storage, flow state depends on that infrastructure.

Therefore:

- The repository provides the **execution management contract**.
- The conversation manager decides where conversations live.
- Whether a database, shared store, or replication is used is a configuration and infrastructure choice.
- Never infer that using `DefaultFlowExecutionRepository` automatically creates durable database records.

## 4. Conversations and `FlowExecutionKey`

When an execution must be saved and resumed across requests, the repository assigns it a `FlowExecutionKey`. The key is the persistent identifier of a run—not the flow ID and not the HTTP session ID.

In the default repository, a conversation has its own ID, and the execution key also identifies the corresponding snapshot. Conceptually:

```text
Flow ID:          checkout
Conversation ID:  conversation-A
Snapshot ID:      snapshot-3
Execution key:    key representing conversation-A + snapshot-3
```

This is a conceptual model, not a guarantee of character strings or URL format. Applications should treat the execution key as an opaque token managed by Web Flow; do not parse its internal structure to infer the user, flow state, or access permissions.

Distinguish:

| Value | Represents | Example |
|---|---|---|
| Flow ID | Definition in registry | `checkout` |
| Conversation ID | Conversation of a logical execution | ID issued by manager |
| Snapshot ID | A snapshot checkpoint in the conversation | Internal ID in snapshot group |
| `FlowExecutionKey` | Key used to retrieve an execution/snapshot | Continuation value issued by the engine |
| HTTP session ID | Browser's HTTP session | Session cookie |

One HTTP session can hold multiple conversations and multiple flow executions. A user opening two independent checkouts can have two different execution keys while logged into the same HTTP session.

**An execution key is not an authorization mechanism.** When handling ordering/payment operations, services must still verify identity, resource ownership, and business conditions.

## 5. What Is a Snapshot and When Is It Used?

A `FlowExecutionSnapshot` is a point-in-time capture of a `FlowExecution`'s state. A snapshot can be used to restore the execution from that exact checkpoint and continue the journey.

An execution can produce a sequence of snapshots:

```text
S1: cart
   │ user submits next
   ▼
S2: shipping
   │ user submits next
   ▼
S3: review
   │ user submits back
   ▼
Restore S2: shipping
```

Snapshot history supports browser Back: a URL/continuation key in browser history can point to an earlier snapshot. When the user navigates back and continues from an older checkpoint, the repository restores the state matching that key.

Snapshots are **not a business log** and must not be used as an audit trail. Snapshots save execution state so a flow can continue; they do not guarantee recording every service call, transaction, or external side effect.

### 5.1. A Snapshot Can Differ from the Currently Running Object

With a snapshot factory that creates copies, a snapshot stores a state instance from the moment of capture. The running execution can advance to another state while the older snapshot continues to represent the previous state.

For example:

- Snapshot `S2` stores the `shipping` state.
- The execution advances to `review` and creates snapshot `S3`.
- Browser Back uses the key pointing to `S2`, and the repository restores `shipping`.
- The user changes their selection and proceeds down a new branch.

Going back is a **flow-control** feature; it does not automatically undo side effects already committed to a database or external system. If a transition created an order or charged a card, restoring an earlier snapshot does not roll back that transaction.

## 6. `FlowExecutionSnapshotFactory`: Creating and Restoring Snapshots

The `FlowExecutionSnapshotFactory` interface defines two operations:

```java
FlowExecutionSnapshot createSnapshot(FlowExecution flowExecution);

FlowExecution restoreExecution(
        FlowExecutionSnapshot snapshot,
        String flowId,
        FlowExecutionKey key,
        MutableAttributeMap<Object> conversationScope,
        FlowExecutionKeyFactory keyFactory);
```

- `createSnapshot(...)` creates a capture from the current execution.
- `restoreExecution(...)` restores an execution from a snapshot, root flow ID, key, conversation scope, and key factory.
- If creating a snapshot fails, the API can throw `SnapshotCreationException`.
- If restoring an execution fails, the API can throw `FlowExecutionRestorationFailureException`.

Spring Web Flow 2.5.x provides two typical factories:

| Factory | How It Works | Suitable When |
|---|---|---|
| `SerializedFlowExecutionSnapshotFactory` | Creates snapshots via Java serialization | Independent copies of the execution are needed to support multi-checkpoint history |
| `SimpleFlowExecutionSnapshotFactory` | Snapshot merely wraps the existing execution without copying execution data | History copies are not needed; typically suitable only when `maxSnapshots=1` |

Your choice of factory affects both history semantics and memory/CPU cost. Never swap factories merely because a class name includes `Simple` or `Serialized`; verify Back/restore requirements and how scoped data is retained.

## 7. `SerializedFlowExecutionSnapshotFactory` and Java Serialization

`SerializedFlowExecutionSnapshotFactory` creates snapshots using **Java Object Serialization**. The corresponding snapshot class is `SerializedFlowExecutionSnapshot`, which implements `Externalizable`/`Serializable`.

General mechanism:

```mermaid
sequenceDiagram
    participant R as Repository
    participant F as SerializedSnapshotFactory
    participant E as FlowExecution
    participant S as SerializedSnapshot
    R->>F: createSnapshot(execution)
    F->>E: Serialize object graph
    E-->>F: Byte representation
    F->>S: Create snapshot (optionally compressed)
    S-->>R: Stored snapshot
    Note over R,S: Next request uses execution key to find snapshot
    R->>F: restoreExecution(snapshot,...)
    F->>S: Deserialize / unmarshal
    S-->>F: Restored FlowExecution
    F-->>R: Execution ready to continue
```

### 7.1. Object Graph Requirements

When Java serialization is used, objects in the graph must obey serialization rules. An object placed in `flowScope`, `viewScope`, `conversationScope`, or execution data can break snapshot creation if it holds non-serializable references.

Common trouble spots:

- ORM entities/proxies with lazy associations or proxies tied to a persistence context.
- `InputStream`, `OutputStream`, sockets, connections, or open resources.
- Services/beans with non-serializable dependencies.
- `HttpServletRequest`, `HttpServletResponse`, or thread-bound request objects.
- Large file byte arrays or collections with thousands of elements.
- Lambdas/inner classes capturing references to non-serializable objects.

Web Flow's `FlowExecutionImpl` supports serialization, but that **does not automatically make every object your application places in scope serializable**.

### 7.2. Compression

`SerializedFlowExecutionSnapshotFactory` exposes a `compress` property to toggle snapshot compression:

```java
snapshotFactory.setCompress(true);
```

Compression reduces storage or transfer bytes, at the cost of extra CPU to compress/decompress. Already-compressed payloads or tiny object graphs may see little benefit. Measure snapshot size, create/restore latency, and CPU before enabling it under high load.

### 7.3. Compatibility During Deployment

Serialized snapshots depend on the classes and object structure at capture time. If you deploy a new version while old executions are active, changes to classes, `serialVersionUID`, class loaders, or flow structure can break restoration.

Define a policy for active executions during rolling deploys:

- Maintain compatibility of serialized objects across the execution lifetime if executions must survive deployments.
- Limit execution lifetime and notify users when they must restart.
- Test restoring snapshots created on the previous build with the new build during deployment verification.
- Never treat the fact that flow XML still loads as proof that old snapshots will restore cleanly.

## 8. `SimpleFlowExecutionSnapshotFactory`: Non-Copying Snapshots

`SimpleFlowExecutionSnapshotFactory` creates a snapshot by **wrapping the current execution** without making an independent copy of the object graph. The API notes this factory is generally suitable only when the repository has `maxSnapshots` set to 1, because there are no separate state copies to preserve history.

This means:

- It avoids copying/serialization overhead.
- It does not provide multi-checkpoint independent history like the serialized snapshot factory.
- Do not configure multiple snapshots expecting each to retain a distinct past state when the factory simply wraps the same execution.
- Browser Back must be tested against the semantics this factory and repository actually provide.

Never pick `SimpleFlowExecutionSnapshotFactory` as a shortcut to "turn off Java serialization" while expecting full Back history to work identically to the serialized factory.

## 9. Limiting Executions and Snapshots

Spring Web Flow allows capping two independent levels when configuring `flow-execution-repository`.

### 9.1. `max-executions`

`max-executions` caps the number of flow executions created **per user session**. This limit applies across all flow definitions combined, not as a separate quota per flow. When the threshold is exceeded, the oldest execution is evicted.

Example: `max-executions="5"`. If a session already holds five managed executions and the user launches a sixth flow, the oldest execution may be evicted per repository policy. The continuation key of the evicted execution will no longer resolve to state.

### 9.2. `max-execution-snapshots`

`max-execution-snapshots` caps the number of history snapshots retained **per execution**.

| Value | Meaning |
|---|---|
| `0` | Disables snapshot history creation; browser Back will not work as with snapshots |
| Positive integer, e.g. `30` | Retains up to the configured number of snapshots per execution |
| `-1` | No limit on snapshot count |

When the snapshot limit is exceeded, older checkpoints may be removed. If the user presses Back to a key pointing to an evicted snapshot, the repository cannot restore that point and may raise `SnapshotNotFoundException`.

**Do not set `-1` just to avoid Back errors.** Unlimited snapshots can grow memory/storage in proportion to active executions and step counts. Balance back-navigation requirements, object graph size, and concurrent load.

## 10. Configuring the Repository in XML and Java

### 10.1. XML Namespace

In a Spring configuration declaring the Web Flow config namespace, you can configure limits as follows:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-executions="5"
            max-execution-snapshots="30" />
</webflow:flow-executor>
```

The snippet assumes `flowRegistry` is declared and the application's MVC adapter uses this `flowExecutor`. The two attributes have distinct meanings:

- `max-executions` controls how many runs are retained per user session.
- `max-execution-snapshots` controls the history depth of each run.

### 10.2. Java Configuration

With Java configuration extending `AbstractFlowConfiguration` in Web Flow 2.x:

```java
@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry())
                .setMaxFlowExecutions(5)
                .setMaxFlowExecutionSnapshots(30)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation("/WEB-INF/flows/checkout/checkout.xml")
                .build();
    }
}
```

The example shows how the builder accepts those limits. In real projects, the registry may configure multiple flow locations, and `FlowExecutor` must be wired into the Spring MVC setup.

### 10.3. When Do You Need a Custom `ConversationManager`?

`FlowExecutorBuilder` allows supplying a custom `ConversationManager`. This is the extension point when an application needs to change how conversations are stored/managed, such as integrating a specialized session infrastructure.

Do not customize the manager merely to change the snapshot count: the builder already provides `setMaxFlowExecutionSnapshots`. When supplying a custom manager, storage location, conversation limits, locking, and lifecycle semantics depend on that implementation; re-test both resumption and cleanup.

## 11. A Save and Restore Cycle

The following model describes the main steps across requests:

1. The flow launches and gets a new `FlowExecution`.
2. The repository begins a conversation and assigns a persistent key.
3. When the execution is saved, the repository creates/updates a snapshot and retains conversation metadata.
4. The response returns a continuation key for the next request via the integration mechanism.
5. The next request submits the key; the executor/repository acquires the appropriate lock and looks up the conversation and snapshot.
6. The snapshot factory restores the execution.
7. The engine processes the event, updates state, and saves the next snapshot.
8. When the root execution ends, the repository ends the conversation and cleans up snapshot history.

```mermaid
sequenceDiagram
    actor U as Browser
    participant X as FlowExecutor
    participant R as DefaultFlowExecutionRepository
    participant C as ConversationManager
    participant F as SnapshotFactory
    U->>X: Launch checkout
    X->>R: Persist execution
    R->>C: Begin conversation
    R->>F: Create snapshot
    F-->>R: Snapshot S1
    R-->>X: Execution key K1
    X-->>U: View + continuation key
    U->>X: Submit event with K1
    X->>R: Resume using K1
    R->>C: Find conversation
    R->>F: Restore snapshot S1
    F-->>R: FlowExecution
    X->>X: Process event
    X->>R: Update execution snapshot
    R->>F: Create snapshot S2
    F-->>R: Snapshot S2
    R-->>X: New continuation key
    X-->>U: Next view + key
```

This is a logical diagram; exact save timing, redirects, next key generation, and view handling depend on `FlowExecutor`, the adapter, and repository configuration. Never assume every HTTP request serializes the entire execution identically across all configurations.

## 12. Locking and Concurrent Requests

`FlowExecutionRepository` exposes `getLock(FlowExecutionKey)` to obtain a `FlowExecutionLock`. The repository contract requires locking an execution before reading or mutating it, then releasing the lock in `finally`.

Conceptual pattern:

```java
FlowExecutionLock lock = repository.getLock(key);
lock.lock();
try {
    FlowExecution execution = repository.getFlowExecution(key);
    // Work inside the locked region per repository contract.
} finally {
    lock.unlock();
}
```

This illustrates the low-level repository API, **not code to paste arbitrarily into controllers**. Normally `FlowExecutor` and Web Flow integration manage this sequence. Interact with the repository directly only when building a suitable extension/integration and you understand the locking contract.

Locks prevent two requests from mutating the same execution in an uncontrolled race. However, locks do not protect database business transactions, replace optimistic locking, or guarantee external actions are never repeated.

Scenarios you must test:

- A user clicks Submit twice rapidly.
- Two tabs submit two requests with the same execution key.
- An older request arrives after a newer request.
- Browser Back restores an older snapshot while another tab has already moved forward.
- Two distinct executions update the same order or reservation concurrently.

Use transactions, version fields, and idempotency keys in business services to protect critical data.

## 13. Common Snapshot/Repository Errors

| Exception / Symptom | Meaning | Possible Cause |
|---|---|---|
| `BadlyFormattedFlowExecutionKeyException` | Key cannot be parsed | Truncated URL/key, malformed format, or invalid request value |
| `NoSuchFlowExecutionException` | Execution not found | Execution finished, evicted by limits, or session expired |
| `SnapshotNotFoundException` | Snapshot referenced by key is gone | Old snapshot history evicted or stale key |
| `SnapshotCreationException` | Failed to create snapshot | Serialization failed or unsupported object graph |
| `SnapshotUnmarshalException` | Could not decode serialized snapshot | Incompatible data/class/classloader or corrupted snapshot |
| `FlowExecutionRestorationFailureException` | Factory could not restore execution | Invalid snapshot, mismatched definition, or missing restore dependency |
| `FlowExecutionAccessException` | Cannot access execution | Conversation/lock/storage error |

When investigating, determine which phase failed:

1. **Parse key:** inspect request/URL and continuation key.
2. **Find conversation:** inspect HTTP session, session store, timeout, and conversation manager.
3. **Find snapshot:** inspect snapshot limits, old keys, browser Back, and lifecycle.
4. **Restore snapshot:** inspect serialization, class versions, class loader, and flow definition.
5. **Process event:** inspect actions/transitions and business exceptions after the execution was restored.

Never collapse every repository error into "the user cancelled the flow." Some errors are stale keys, some are session expirations, and some are non-serializable objects; recovery and user messages should match the cause.

## 14. Impact on Browser Back and Duplicate Submission

### 14.1. Back Depends on Snapshot History

When snapshot history is enabled, browser Back can use a continuation key pointing to an earlier checkpoint. If `max-execution-snapshots="0"` is set, snapshot history is disabled; Web Flow documentation notes that browser Back will not work via snapshots and keys pointing to unrecorded snapshots fail.

If the limit keeps only 3 snapshots, a user pressing Back to an older evicted checkpoint also cannot restore it. Size the limit according to how many steps users genuinely need to backtrack.

### 14.2. Back Does Not Reverse Side Effects

Suppose in state `confirm`, the flow invokes a service to create an order and commits the transaction. If the user presses Back to `review`, the snapshot restores only **flow control state**; it does not delete the persisted order.

Therefore, actions with side effects need:

- Idempotency keys or duplicate-processing protection.
- Business-state checks before re-executing.
- Explicit compensation/reversal logic if the business permits undoing.
- Clear separation between read actions and write actions.

### 14.3. Completion Invalidates History

`DefaultFlowExecutionRepository` invalidates the execution upon completion: the conversation and its associated snapshots are removed. This frees memory and prevents an old continuation key from resuming the same logical execution after it has finished.

## 15. Optimizing Snapshot Size and Performance

Each snapshot can carry execution state and the object graph held in scopes. If a flow keeps entire JPA entities, large lists, uploaded files, or binary blobs, snapshots grow sharply in size and create/restore cost.

Guidelines:

- Keep IDs, codes, and small DTOs instead of large aggregate/entity graphs.
- Never store streams, connections, request/response objects, or services in flow scope.
- Move large lists to paginated queries; keep only the needed selection.
- Enable only as many snapshots as required for the intended Back experience.
- Measure create/restore times, serialized bytes, heap, GC, and concurrent executions.
- If using compression, measure both payload size and CPU.
- Track snapshot creation/restoration failure rates and stale-key counts.

Estimation example: if each snapshot is 200 KiB and an execution retains 20 snapshots, history payloads total around 4,000 KiB (nearly 3.9 MiB) before counting metadata, conversation state, and storage overhead. This is only illustrative multiplication; actual heap footprint and byte stream sizes must be measured.

Never "optimize" by setting `max-execution-snapshots="0"` without evaluating the impact on Back, refresh, and multi-tab users.

## 16. Testing the Repository and Snapshots

An integration test suite should verify both save/restore behavior and history limits.

| Test Case | How to Execute | Expected Result |
|---|---|---|
| Launch execution | Launch `checkout` | Execution key and initial state are produced |
| Resume | Submit event with current key | Execution restores right state and handles event |
| Back snapshot | Save multiple steps, use valid old key | Restores previous state from history |
| Exceed snapshot limit | Configure small limit, traverse many states | Oldest snapshot evicted per policy |
| Disable snapshots | Set limit 0 and test browser Back | Do not expect old history restoration |
| Multiple executions | Create more than `max-executions` in one session | Oldest execution is evicted |
| Root completion | Reach end-state | Execution's conversation/snapshots are invalidated |
| Session timeout | Expire HTTP session then resume key | Old conversation/session cannot be found |
| Serialization failure | Place non-serializable object in scope | Snapshot creation fails appropriately |
| Post-deploy restore | Create snapshot on old build, restore on new build | Verify compatibility or expiration policy |
| Concurrent requests | Send two simultaneous requests with same key | State is not corrupted; lock/stale key handled cleanly |
| Subflow | Enter and finish a subflow | Root execution and flow session stack restore properly |

For automated tests, use `spring-webflow-test` for state/event verification and integration tests wired with the same `FlowExecutor`/repository your app uses. Tests that only initialize `FlowDefinitionRegistry` or inspect XML do not prove snapshot restoration works.

### 16.1. Diagnostic Checklist When Back or Resume Fails

1. Was the key sent intact in the request?
2. Does the HTTP session still exist, and did the request hit the right app/node?
3. Did the conversation manager find the conversation?
4. Is the snapshot ID still in the snapshot group?
5. Is the snapshot factory serialized or simple?
6. Does the object graph contain any non-serializable field?
7. Are class versions and flow definitions compatible with the old snapshot?
8. Did `max-executions`/`max-execution-snapshots` evict the requested checkpoint?
9. Did the execution already complete and get invalidated?
10. Are two concurrent requests or another tab using the same execution?

## 17. Key Takeaways

`DefaultFlowExecutionRepository` coordinates `ConversationManager` and `FlowExecutionSnapshotFactory` to save, look up, restore, and remove executions. A conversation defines the management scope of a logical execution; a snapshot captures a restorable state checkpoint; an execution key lets the repository locate that checkpoint.

Two limits to remember are `max-executions` (executions per user session, spanning all flow definitions) and `max-execution-snapshots` (history snapshots per execution). Snapshot history enables browser Back; disabling snapshots or letting history be evicted renders older keys unrecoverable.

In deployment, choose the right snapshot factory, keep object graphs lean and serializable when using the serialized factory, test post-deploy restoration, and protect business side effects with transactions and idempotency. **Snapshots restore flow state; they do not undo executed business work.**

### References

- [Spring Web Flow 2.5.1 — DefaultFlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html) — conversations, snapshot groups, completion invalidation.
- [Spring Web Flow 2.5.1 — FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html) — saving/restoring executions, keys, and locking.
- [Spring Web Flow 2.5.1 — System Setup: Tuning FlowExecution persistence](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) — `max-executions` and `max-execution-snapshots`.
- [Spring Web Flow 2.5.1 — FlowExecutionSnapshotFactory API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/snapshot/FlowExecutionSnapshotFactory.html) — contract for creating and restoring snapshots.
- [Spring Web Flow 2.5.1 — SerializedFlowExecutionSnapshotFactory API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html) — Java serialization and compression.
- [Spring Web Flow 2.5.1 — SimpleFlowExecutionSnapshotFactory API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/snapshot/SimpleFlowExecutionSnapshotFactory.html) — execution-wrapping snapshots and non-copying limitations.
- [Spring Web Flow 2.5.1 — SessionBindingConversationManager API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html) — managing conversations in the HTTP session.
