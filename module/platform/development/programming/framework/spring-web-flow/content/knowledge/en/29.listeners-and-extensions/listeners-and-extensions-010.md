# Extending the Repository or ConversationManager When Specific Requirements Arise

In Spring Web Flow, a journey such as service registration can walk through data entry, verification via a subflow, review, and confirmation. Between two requests, the framework must keep the running execution alive, identify the right interaction session, and restore state to process the next event. The repository and `ConversationManager` sit at the infrastructure layer to handle this work.

Belonging to the **Listeners and Extensions** chapter of the **SPRING_WEB_FLOW** module, this lesson explains how to choose the right extension point when default mechanisms no longer meet requirements. The goal is to keep modeling navigation with states, events, transitions, and subflows while controlling where state lives, resource limits, contention across requests, and error recovery.

## 1. Define Requirements Before Replacing Defaults

A solid extension requirement describes observable behavior and acceptance criteria. "Use Redis because it's modern" does not define a problem to solve. "After node A stops, the next request hitting node B resumes the execution within the allowed timeout" is a testable requirement.

| Requirement | Approach to Consider First | When Deeper Extension Is Needed |
| --- | --- | --- |
| At most eight open journeys per session | Configure execution/conversation limits | Custom quotas per user group or tenant |
| Reduce memory used for Back-button history | Limit snapshot count; shrink model size | Custom history retention policy configuration cannot express |
| Measure execution save and restore time | Decorator around repository or storage layer | Need metrics on internal steps lacking observation hooks |
| Resume journey on a different node | Evaluate session replication or shared sessions and locking | System needs an independent conversation store with cross-node locking |
| Let users save a draft and resume days later | Save a business draft with its own ID and authorization | Keep long-lived executions only after solving version compatibility and lifecycle |
| Reject saving overly large snapshots | Measure payloads and bound models first | Need enforcement policy in the snapshot factory or repository |

Shared-store, per-tenant quota, and business-draft options in the table above are application design analyses; they are not features that appear automatically merely by swapping a Spring bean.

An example acceptance criterion:

> Two requests sending the same execution to two nodes must not concurrently overwrite each other's state. If the execution expires, the application displays a recovery path from a saved draft rather than re-submitting the confirmation operation.

If you only need to record flow starts, state changes, or completion, a listener is usually sufficient. If you must change how state is stored, locked, or identified across executions, look down at the SPIs below. Never put business navigation into the repository: transitions still belong in the flow definition, and business logic still belongs in services.

## 2. Repository and `ConversationManager` Have Distinct Responsibilities

### 2.1. `FlowExecutionRepository`: Storing and Restoring Executions

`FlowExecutionRepository` is the contract for saving, retrieving, and removing executions. Its main operations include `parseFlowExecutionKey`, `getLock`, `getFlowExecution`, `putFlowExecution`, and `removeFlowExecution`. Executions are looked up by `FlowExecutionKey`; fetching, saving, or removing must honor the key contract. This is Web Flow's runtime repository, not a Spring Data repository for orders. See [FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html).

In the default implementation, `DefaultFlowExecutionRepository` coordinates a conversation and execution snapshots. A conversation manages one logical interaction; snapshots allow returning to earlier points of the execution. When the execution ends, the default repository cleans up the conversation and its history. See [DefaultFlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html).

### 2.2. `ConversationManager`: Managing Logical Interaction Areas

`ConversationManager` provides three operations:

- `beginConversation(parameters)`: starts a conversation.
- `getConversation(id)`: retrieves an existing conversation.
- `parseConversationId(encodedId)`: converts a string representation into a `ConversationId`.

The `Conversation` object provides locking, attributes, and termination. Notably, two lookups for the same ID must refer to the same logical state, even if they are not required to return the same Java object instance. See [ConversationManager API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/ConversationManager.html).

`SessionBindingConversationManager` stores conversations in a session attribute map. It can cap the number of active conversations and evict the oldest one when the cap is exceeded. If an application runs multiple managers for independent executors, give them distinct `sessionKey` values. See [SessionBindingConversationManager API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html).

### 2.3. Seeing the Full Path

```mermaid
flowchart TD
    A[Spring MVC and FlowHandlerAdapter] --> B[FlowExecutor]
    B --> C[FlowExecutionRepository]
    C --> D[Snapshot factory]
    C --> E[ConversationManager]
    E --> F[Conversation: lock and attributes]
    F --> G[Session or application-implemented store]
    B --> H[Flow execution: states, events, transitions, subflows]
```

The diagram depicts roles, not an assertion that every implementation shares the exact same internal structure. If you replace only where conversations are stored while keeping the default repository, the application preserves most of the built-in snapshot mechanism. If you replace the repository itself, the application takes on responsibility for execution keys, history, and execution restoration.

## 3. Distinguishing Infrastructure Conversations from Flow Scopes

The word "conversation" appears in both the storage layer and the scope model, yet the two concepts are not identical.

| Concept | Role in a Multi-Step Journey |
| --- | --- |
| `requestScope` | Data needed within the current request being processed |
| `viewScope` | Data tied to an active `view-state` |
| `flowScope` | Data of one flow session; subflows have their own flow scope |
| `conversationScope` | Data shared within an interaction across the root flow and subflows |
| Infrastructure `Conversation` attributes | Where the repository can store technical data for save and restore |
| HTTP session | User session context, which can hold multiple independent conversations |

The `Conversation` API explicitly notes that its attributes are not equivalent to `conversationScope` in an execution. `Conversation` is also not safe for arbitrary cross-thread sharing; it must be locked before manipulating attributes or ending it. See [Conversation API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/Conversation.html).

For example, a registration flow might have:

```text
flowScope.registrationForm   = data being entered in the root flow
conversationScope.draftId    = draft ID shared with verification subflow
HTTP session                 = session context and open conversations
Conversation attributes      = internal data managed by the repository
```

If a custom manager persists only variables declared by developers in `conversationScope`, it can drop technical metadata that the repository relies on. Designs must honor the full attribute contract of `Conversation` rather than guessing internal key names.

You also should not promise that the Back button rolls back all shared data to prior values. `conversationScope` can be shared across multiple physical copies of an execution. `FlowExecutionFactory`'s restoration mechanism receives this scope independently of the deserialized execution. Therefore, test Back behavior with shared data and separate irreversible business decisions from UI history. See [FlowExecutionFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionFactory.html).

## 4. Try Configuration Before Writing a New SPI

The example below uses the built-in manager, setting a limit of eight conversations and a three-second lock timeout. These are illustrative values to tune according to real processing times.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.FlowExecutorBuilder;
import org.springframework.webflow.conversation.ConversationManager;
import org.springframework.webflow.conversation.impl.SessionBindingConversationManager;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowRuntimeConfig {

    @Bean
    public ConversationManager conversationManager() {
        SessionBindingConversationManager manager =
                new SessionBindingConversationManager();
        manager.setMaxConversations(8);
        manager.setLockTimeoutSeconds(3);
        manager.setSessionKey("registration.conversations");
        return manager;
    }

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            ConversationManager conversationManager) {

        return new FlowExecutorBuilder(flowRegistry)
                .setConversationManager(conversationManager)
                .setMaxFlowExecutionSnapshots(12)
                .build();
    }
}
```

`FlowDefinitionRegistry` must already be configured by the application; the snippet shows only the runtime layer. Spring MVC's `FlowHandlerAdapter` must be wired to this `FlowExecutor`. If the adapter still points to another executor, the declared manager bean will have no effect on real requests.

`FlowExecutorBuilder` exposes `setConversationManager`. In XML using the Web Flow namespace, use the `conversation-manager` attribute on `flow-execution-repository`. See [FlowExecutorBuilder API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowExecutorBuilder.html) and the [Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

Three notes when changing configuration:

1. Eight conversations is a per-session limit for this manager, not eight users system-wide.
2. When the limit is exceeded, an older tab can lose its execution. The product needs an appropriate user-facing response for that situation.
3. The snapshot limit governs how much history remains usable. Setting `0` to disable snapshots does not equate to an unlimited Back policy; per the Web Flow guide, old keys can point to unrecorded snapshots.

Do not assume reducing the lock timeout makes processing faster. It only shortens how long a request waits before failing to acquire the lock; a slow service call in an action still must be measured and optimized separately.

## 5. Small Extension via Decorator Before Replacing the Store

Suppose the requirement is to measure counts and latency for starting, fetching, and parsing conversation IDs. A decorator can keep the existing manager while adding observation.

```java
import java.util.Objects;
import java.util.function.Supplier;
import org.springframework.webflow.conversation.Conversation;
import org.springframework.webflow.conversation.ConversationId;
import org.springframework.webflow.conversation.ConversationManager;
import org.springframework.webflow.conversation.ConversationParameters;

public final class ObservedConversationManager
        implements ConversationManager {

    public interface Recorder {
        void record(String operation, long elapsedNanos, boolean success);
    }

    private final ConversationManager delegate;
    private final Recorder recorder;

    public ObservedConversationManager(
            ConversationManager delegate, Recorder recorder) {
        this.delegate = Objects.requireNonNull(delegate);
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public Conversation beginConversation(ConversationParameters parameters) {
        return observe("begin", () -> delegate.beginConversation(parameters));
    }

    @Override
    public Conversation getConversation(ConversationId id) {
        return observe("get", () -> delegate.getConversation(id));
    }

    @Override
    public ConversationId parseConversationId(String encodedId) {
        return observe("parse", () -> delegate.parseConversationId(encodedId));
    }

    private <T> T observe(String operation, Supplier<T> action) {
        long started = System.nanoTime();
        boolean success = false;
        try {
            T result = action.get();
            success = true;
            return result;
        } finally {
            try {
                recorder.record(operation, System.nanoTime() - started, success);
            } catch (RuntimeException ignored) {
                // Example policy: metric failures must not break the request.
                // Production systems need an independent channel for metric errors.
            }
        }
    }
}
```

Wrap the `conversationManager` bean return value with this decorator, using an application-implemented `Recorder`. The recorder should execute quickly, avoid long blocking I/O on the request thread, and use bounded label values such as `begin`, `get`, and `parse`.

This example returns the delegate's `Conversation` object untouched. Therefore, it does not measure lock hold time, does not directly measure snapshot reads, and does not turn the session manager into a distributed store. If you must measure `lock()` or `end()`, decorate `Conversation` as well while preserving the relationship between ID, state, and lock.

Never use execution keys, session IDs, or user IDs as metric labels. They explode time-series cardinality and risk leaking sensitive information. Trace logs should use a dedicated correlation ID with the application's masking policy.

## 6. When Do You Truly Need to Replace `ConversationManager`?

A case worth considering is a multi-node application wanting conversations in a shared store while keeping the standard repository and snapshot factory. Here, the new manager must do more than `GET` and `SET`.

### 6.1. Contract to Preserve

| Component | Responsibility of a Custom Implementation |
| --- | --- |
| `ConversationId` | Stable across the conversation lifecycle; has a parseable string representation |
| `beginConversation` | Create a valid record, enforce quotas, and bind ownership context |
| `getConversation` | Return a handle to the same logical state; detect missing or expired conversations |
| `parseConversationId` | Validate format; do not turn parsing into an authorization check |
| `Conversation.lock/unlock` | Provide exclusive access across the required scope |
| Read, write, remove attributes | Preserve the data semantics used by the repository |
| `Conversation.end` | End lifecycle, clean up resources, prevent stale requests from reviving data |

Quota, TTL, ownership, and storage policies are decisions of the implementation in this example; the interface does not enforce them automatically.

### 6.2. Illustrative Data Model

A storage schema can separate metadata, attribute payload, and lock details:

```text
ConversationRecord
  id
  ownerBinding        // binding to session or authenticated user/tenant
  createdAt
  expiresAt
  revision
  lifecycleStatus     // ACTIVE or ENDED
  attributesPayload   // complete attribute encoding per chosen codec

LockRecord
  conversationId
  ownerToken
  fencingToken
  leaseUntil
```

This is a suggested application model, not an internal Spring Web Flow schema. How `attributesPayload` is encoded must support the value types the repository actually stores. Naively serializing arbitrary objects to JSON is not enough to guarantee restoring runtime executions.

If multiple handles exist for the same ID within one request, they must share mutable state or use consistent re-reads. For example, if handle 1 writes an attribute under a lock, handle 2 must observe the updated value; two unsynchronized local copies will lose updates.

### 6.3. Defining an Expiration Policy

Decide clearly whether TTL is idle time or an absolute deadline. If idle time, define which operations renew it: successful requests, snapshot writes, or every read? Allowing failed accesses to renew TTL can prevent cleanup from occurring as expected.

TTLs of the conversation, snapshots, and related scoped data must align. If metadata stays alive after snapshots expire, the system cannot continue normally. If snapshots remain after the conversation has ended, never auto-recreate a conversation to serve an old key.

An active lock must also never be silently deleted mid-operation merely because a TTL elapsed. The design must specify renewal, post-lock state verification, and behavior when resources are reclaimed.

## 7. Locking Must Cover the Entire Read – Process – Write Cycle

The most common mistake when moving conversations to a shared store is locking only around the write call. Two requests can still read the same stale state, process separate events, and sequentially overwrite each other's results.

Logical cycle to protect:

```text
receive execution key
    -> parse key and identify conversation
    -> acquire lock
    -> re-verify existence / access permissions
    -> restore execution
    -> process event, binding, validation, action, and transition
    -> save paused state or clean up ended execution
    -> release lock
```

In a normal Web Flow request, the executor coordinates this cycle through the repository contract. Individual controllers are not expected to acquire locks or save executions manually.

Illustrative code showing the lock contract at the infrastructure layer:

```java
FlowExecutionLock lock = repository.getLock(key);
lock.lock();
try {
    FlowExecution execution = repository.getFlowExecution(key);
    // Perform required infrastructure work under the same lock.
    // Normal web requests let FlowExecutor coordinate event processing.
} finally {
    lock.unlock();
}
```

Placing `lock()` before `try` here is intentional: if acquiring the lock fails, `unlock()` is not called on an unowned lock. Every exit path after successfully acquiring the lock must release it.

### 7.1. Local Locks Do Not Protect Two Nodes

`ReentrantLock` or `synchronized` on node A does not stop node B from writing the same conversation. Shared session storage also does not automatically prove multi-attribute mutations are serialized across nodes. When choosing a shared-session solution, inspect that solution's change-persistence and concurrency mechanisms.

With a distributed store, you need a locking or versioning strategy strong enough to guard the entire processing cycle. Using compare-and-set only at the end can detect write conflicts, yet business actions that already ran earlier may still have caused duplicate side effects.

### 7.2. Expired Leases Create Stale Writers

Suppose node A holds a ten-second lease, then pauses due to a long GC. Node B acquires a new lease; when A resumes, A may still believe it holds the lock.

In a lease-based design, address at least:

- Owner tokens so only the current holder can release the lock.
- Lease renewal or bounded processing timeouts.
- Monotonically increasing fencing tokens or equivalent mechanisms to reject writes from stale lock holders.
- Write validation at the storage layer, not solely in application memory.

These mechanisms belong to the application's distributed systems design. Spring Web Flow does not add them automatically when a new `ConversationManager` is registered.

Conversation locking also does not replace business idempotency. Two sequential requests can still try to confirm the same order. Confirmation services still need business locks, database constraints, or idempotency keys.

## 8. When Do You Need to Extend `FlowExecutionRepository`?

Replacing the repository makes sense when requirements affect execution key semantics, snapshot history, restoration mechanics, or execution storage policies that replacing the manager alone cannot solve—for example, a snapshot store with its own retention rules requiring control over updates, history pruning, and restoration.

There are three levels of intervention:

1. **Decorator around the repository:** adds instrumentation or policies at the call boundary while keeping the inner implementation.
2. **Subclassing an appropriate support class:** reuses parts of the locking, conversation, or snapshot machinery after inspecting your version's extension points.
3. **Full SPI implementation:** assumes full responsibility for save, restore, locking, and error contracts, as well as the execution key issuance mechanism used by the execution factory.

Never assume a repository has only `save` and `load`. Replacing it that way easily overlooks key revocation, history cleanup on completion, or restoring an execution at an older snapshot.

### 8.1. Wiring the Repository to the Execution Factory

`FlowExecutorImpl` receives a definition locator, execution factory, and repository via constructor. `FlowExecutionImplFactory` exposes `setExecutionKeyFactory` to wire the key issuance strategy. With the default repository, the repository itself acts as the key factory. See [FlowExecutorImpl API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/executor/FlowExecutorImpl.html) and [FlowExecutionImplFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.html).

The configuration below demonstrates assembling components manually. It uses the standard repository to highlight the wiring points rather than implementing a custom store:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.conversation.ConversationManager;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.impl.FlowExecutionImplFactory;
import org.springframework.webflow.execution.repository.impl.DefaultFlowExecutionRepository;
import org.springframework.webflow.execution.repository.snapshot.SerializedFlowExecutionSnapshotFactory;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.executor.FlowExecutorImpl;

@Configuration
public class ExplicitWebFlowRuntimeConfig {

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            ConversationManager conversationManager) {

        FlowExecutionImplFactory executionFactory =
                new FlowExecutionImplFactory();

        SerializedFlowExecutionSnapshotFactory snapshotFactory =
                new SerializedFlowExecutionSnapshotFactory(
                        executionFactory, flowRegistry);

        DefaultFlowExecutionRepository repository =
                new DefaultFlowExecutionRepository(
                        conversationManager, snapshotFactory);
        repository.setMaxSnapshots(12);

        executionFactory.setExecutionKeyFactory(repository);

        return new FlowExecutorImpl(
                flowRegistry, executionFactory, repository);
    }
}
```

Choose this configuration **instead of** the `FlowExecutorBuilder` configuration from the previous section; do not register two `flowExecutor` beans. A `ConversationManager` bean must still be provided.

If you replace the repository with a subclass of `DefaultFlowExecutionRepository`, you can continue leveraging its key-factory role. If you create a decorator implementing only `FlowExecutionRepository`, do not pass it to `setExecutionKeyFactory` because the two interfaces differ. Keep the underlying key factory or supply a compatible implementation so generated keys and repository-read keys always share the same semantics.

When assembling the runtime manually, also forward any listener loaders and execution attributes used by your application to the execution factory. The minimal snippet above does not automatically copy customizations present in another builder. Inspecting [Spring Web Flow's FlowExecutorBuilder](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/config/FlowExecutorBuilder.java) shows how repository, snapshot factory, and key factory are wired; verify against your project's exact dependency version when implementing.

### 8.2. Do Not Deserialize and Immediately Return an Execution

An execution just read from bytes still needs runtime references restored, such as flow definitions and related components. `SerializedFlowExecutionSnapshotFactory` builds snapshots via Java serialization and restores executions with the definition locator, key, conversation scope, and key factory. See [SerializedFlowExecutionSnapshotFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html).

Thus, custom code like this is insufficient:

```text
bytes = store.get(key)
execution = deserialize(bytes)
return execution
```

You must use or faithfully reproduce the full restoration mechanism required by the SPI. That is why keeping the standard snapshot factory is preferable when the real goal is merely changing where conversations are stored.

## 9. Serialization, Capacity, and Version Compatibility

When choosing serialized snapshots, data inside form models and related scopes must fit that serialization mechanism. A form with a few simple fields is far easier to manage than an object graph holding entities, lazy proxies, services, or open resources.

Example DTO for form state:

```java
import java.io.Serializable;

public final class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String draftId;
    private String contactEmail;

    public String getDraftId() {
        return draftId;
    }

    public void setDraftId(String draftId) {
        this.draftId = draftId;
    }

    public String getContactEmail() {
        return contactEmail;
    }

    public void setContactEmail(String contactEmail) {
        this.contactEmail = contactEmail;
    }
}
```

This DTO supports form binding via getters/setters and brings no services into the snapshot. Validation constraints still belong in the application's validation layer; the repository is not responsible for validating emails or registration rules.

Design principles to follow:

- Store IDs and essential form fields; reload business entities through services when needed.
- Place uploaded files in temporary external storage and keep a file identifier rather than raw bytes inside the execution.
- Measure the actual serialized size of snapshots and whole conversations, not just the field count on DTOs.
- Bound execution counts, snapshot counts, and payload sizes according to your resource budget.
- Deserialize data only from trusted stores, with access controls and filtering appropriate for your runtime.

Rough capacity estimate before overhead and replication:

```text
10,000 active sessions
× 4 executions/session
× 12 snapshots/execution
× 40 KiB/snapshot
≈ 18.3 GiB
```

This is a hypothetical calculation showing the multiplicative effect of limits; real sizing must also account for metadata, conversation scope, locks, replicas, and encoding overhead.

`serialVersionUID` does not guarantee an execution from an older application release will run on a newer release. Renaming states, changing subflow structure, or modifying model classes can all break restoration. For rolling deployments, plan compatibility policies, version-pinned routing, or controlled termination of older executions. If migration is unsupported, allow recovery from a saved business draft instead of promising seamless continuation of every old execution.

## 10. Designing Error Handling and Recovery Without Duplicate Side Effects

A shared conversation store becomes a dependency on the request path. Each failure category needs distinct handling:

| Situation | Possible Designed Response | What to Avoid |
| --- | --- | --- |
| Malformed key | Report invalid request and offer a fresh start | Interpolating the key into queries or logging raw untrusted input |
| Expired or evicted conversation | Inform the user the interaction ended; reopen draft if authorized | Creating a blank conversation under the old ID |
| History snapshot pruned | Explain the old step is unavailable; offer a verified continuation path | Pretending the old screen and state were restored |
| Lock acquisition failure | Inform the user the journey is currently busy; allow safe retry | Running actions without holding the lock |
| Store temporarily unreachable | Surface infrastructure failure to the error-handling layer | Pretending no conversation exists or silently falling back to local memory |
| Business write committed yet snapshot save failed | Look up business result by stable identifier | Automatically re-sending payment or confirmation |
| Version-incompatible payload | Offer reopening from business draft and log technical cause | Catching all exceptions and forcing the execution into an arbitrary state |

These are application policies to implement and test. Not every repository error turns into an event catchable by a flow transition. For example, failing to restore an execution can happen before a valid flow context exists; such cases must be handled at the Web Flow/MVC integration layer or matching exception handler.

A typical failure sequence:

```text
1. The confirm event is processed.
2. The service persists the order with a stable submissionId.
3. Saving execution state fails due to a store connection drop.
4. The user clicks retry.
```

At step 4, merely restoring the old snapshot cannot tell whether the business write failed. The service must recognize the already-processed `submissionId` and return the existing result, or enforce an equivalent deduplication mechanism. UI snapshots and business data writes rarely share a single atomic transaction.

Drafts must also enforce ownership checks when reopened. An ID stored in `conversationScope` links the journey, but never replaces authorization checks on the draft itself.

## 11. Testing the Contract, Not Just the Happy Path

The scenarios below form a test plan for custom extensions. You cannot prove a distributed store works correctly using only an in-memory map unit test.

### 11.1. Contract Tests for `ConversationManager`

1. Create a conversation, encode its ID to string, and parse it back; the parsed ID must access the same interaction.
2. Under a lock, write and read back an attribute; test attribute removal.
3. Obtain two handles for the same ID; mutations via one handle must be visible consistently through the other per contract.
4. End the conversation; subsequent access must report non-existence without resurrecting data.
5. Test quotas and TTL, including a request waiting on a lock when the conversation expires.
6. Verify two sessions/tenants cannot read each other's conversations merely by knowing an ID.

### 11.2. Execution Integration Tests

For a flow `enterDetails -> verifySubflow -> review -> done`:

- Submit a valid form, create snapshots, restore, and assert state and model match.
- Submit an invalid form, assert validation errors and input preservation across redirects/restorations per configuration.
- Enter and exit the subflow, checking both private flow scope and shared conversation scope.
- Use an older key still within history limits, verifying Back behavior and shared data.
- End the flow and confirm older keys cannot resume a completed execution.
- Evict older snapshots per the cap and verify the error path when accessing an evicted key again.

Pure flow tests often bypass a real repository. Add tests running through the executor or real request paths to verify wiring, serialization, and persistence.

### 11.3. Multi-Node Concurrency and Failure Tests

```text
Setup: same execution key K, two instances A and B, one shared store.

A acquires the lock and pauses at a barrier before writing.
B sends a request to resume K.
Verify B waits or fails per policy, without running concurrently.
Let A finish; verify final state and business side-effect count.

Repeat with A paused, lease expiring, and A waking up again.
Verify the write from the stale lock holder is rejected.
```

Use barriers/latches or deterministic process controls instead of guessing with `sleep`. Also inject a failure right after business commit and before snapshot persistence, as that exposes unsafe retry designs.

## 12. Practice Exercise: Choosing the Minimal Change to Meet Requirements

### Context

A service-registration application runs on Spring MVC and Spring Web Flow. Users open multiple tabs; memory grows because models retain excess data. The operations team wants to measure conversation-management latency and is considering moving state to a shared store.

### Implementation Steps

1. Write acceptance criteria: max eight conversations/session, max twelve snapshots/execution, measurable `begin/get/parse` latency, and no data leakage across tabs.
2. Use `SessionBindingConversationManager` and the runtime setup from section 4; slim down the model, keeping IDs instead of large objects.
3. Wrap the manager with `ObservedConversationManager`; test both success and failure metrics, ensuring metric errors never mask underlying errors.
4. Test Back, validation, subflows, and eviction of the oldest tab when limits are exceeded.
5. If node failover is required, write explicit criteria for shared sessions or a distributed manager; add cross-node lock tests before switching stores.
6. If multi-day draft persistence is the goal, implement a business draft and launch a fresh execution from an authorized draft.

### Outcomes You Should Be Able to Explain

- Why configuration or a decorator sufficed for the initial requirements?
- If replacing the manager, which parts of the repository and snapshots remain intact?
- If replacing the repository, how are the key factory and execution restoration wired together?
- How does the system respond when the execution is gone yet the business draft still exists?
- After a successful confirmation whose snapshot save failed, what prevents the order from being created a second time?

The guiding rule is to tie every infrastructure change to a testable requirement. Keep navigation in flows, binding and validation in their layers, and business logic in services; extend the repository or `ConversationManager` only as far as needed to satisfy committed storage, concurrency, and recovery guarantees.
