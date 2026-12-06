# Testing Execution Recovery During Server Failover

## 1. Purpose and Meaning of Execution Recovery

A user is at the application review step on server A. Server A stops or is drained from the cluster for a new deployment. The next request arrives at server B. The question to verify is: does B resume the exact in-progress execution with the right state and application-confirmed data, or does it merely launch a brand-new flow?

In **SPRING_WEB_FLOW**, a multi-step journey maintains its own orchestration state: current state, form data, parent/child flow sessions, and metadata required to continue processing events. Having business data in the database does not automatically mean enough state exists to restore that execution.

After this lesson, you will be able to:

- Identify data and components that must exist outside the old node's memory.
- Distinguish sticky sessions, session replication, shared session storage, and business state persistence.
- Design an A → B test proving the execution was genuinely restored.
- Verify serialization, scopes, subflows, version compatibility, and mid-flight failures.
- Measure recovery time, state loss levels, and snapshot storage overhead.
- Recognize single-JVM lock limits and test side effects under retries or concurrency.

This lesson references Spring Web Flow 3.0.0 APIs as its baseline. Session/repository architecture is an application choice; examples do not assume the project already uses Redis, replication, or a distributed repository. No actual server shutdowns, load-balancer changes, or live cluster tests were run while authoring this lesson.

## 2. What Must the Recovery Contract Specify?

Before designing tests, write a recovery contract for the journey. Example:

```text
Flow: application
Protected checkpoint: reviewApplication
Data: draftId, title, draftVersion, operationId
Scenario: node A fails after the review response completed
Next request: confirm, handled on B
Outcome: resume the same conversation without re-running root flow initialization
Side effect: one application confirmed exactly once per business key
If unrecoverable: defined notice and recovery path
```

The contract must also specify:

| Component | What Must Be Clarified |
|---|---|
| Failure scope | Graceful drain, crash, network partition, or session store outage |
| Protected state | Which confirmed steps and data survive node switch |
| Recovery time | Measured from which milestone to which milestone, and acceptable threshold |
| Acceptable state loss | Can an acknowledged change that already returned a success response be lost? |
| Version compatibility | Same build only, or rolling-deployment build pairs as well |
| Concurrency | Can A and B process the same execution concurrently for a window? |
| Unrecoverable response | Restart, reload draft from database, or require re-authentication |

If the requirement is "restore the old execution", silently starting a new flow and reloading a draft is a different recovery mechanism. It may satisfy product requirements when intentionally designed, but must never be cited as proof that the original execution was restored.

## 3. What Must Travel with the Execution

### 3.1. Execution Keys Are Only Part of the Lookup Path

`FlowExecutionRepository` stores and restores executions by key; the key itself does not carry all data needed for another node to resume in every architecture. Node B must reach the state store referenced by that key. See [FlowExecutionRepository 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html).

Never parse the key format yourself and treat part of the string as a business identifier. In tests, treat the key as a framework-generated opaque token and let subsequent requests send it back via the active view/adapter mechanism.

### 3.2. State Layers

| State Layer | Examples | What Must Be Checked on B |
|---|---|---|
| HTTP session and identity | Session handle, principal, CSRF context | Request remains bound to the right user and session |
| Conversation/repository | Conversation container, snapshot group, conversation scope | Required conversation and checkpoint can be located |
| Flow execution | State, flow scope, retained view scope, subflow stack | Running journey can be read and resumed |
| Definitions and services | Flow XML, state IDs, action beans, listeners | Compatible versions exist to rebuild runtime pieces |
| Business data | Draft, operation ID, committed state | No duplicate writes and no loss of consistency |
| External-to-snapshot resources | Uploaded files, temp files, local node files | Accessible from B or reconstructible |

`SessionBindingConversationManager` stores conversations in the session attribute map. Under this manager, node-switching capability also depends on how that session is shared or replicated. See [SessionBindingConversationManager Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html).

### 3.3. Restoration Does Not Stop at Deserialization

With Java-serialized snapshots, deserialized data must still be wired back to flow definitions and runtime components. `FlowExecutionImplFactory.restoreFlowExecution()` accepts the flow definition, key, conversation scope, and subflow locator to restore transient state. Conversation scope is typically kept outside the serialized execution itself because it may be shared across multiple snapshots of the same conversation. See [FlowExecutionImplFactory Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.html).

Therefore, a test calling `ObjectInputStream.readObject()` successfully does not prove node B has an execution ready to accept events. You must exercise the actual restore path of the repository/executor.

## 4. Evaluate Architecture Before Testing

| Architecture | While A Is Alive | When A Fails | Conclusion to Verify |
|---|---|---|---|
| Local session, no affinity | Requests may hit a node lacking state | Execution can be lost | No cross-node state preservation |
| Local session, sticky sessions | User usually returns to A | B may lack state | Affinity alone is not recovery |
| Session replication | B may receive a session replica | Depends on replica freshness and completeness | Test replication and confirmed state |
| Shared session store | Nodes can read the same logical session | Depends on store, serializer, and write handling | Test integration and cross-node races |
| Shared custom repository | Flow state may live outside session | Depends on repository implementation | Test identity, conversations, and locks |
| DB storing drafts only | Business data can be reloaded | May require building a new flow | Do not assume old execution is restored |

Using Spring Session is a session integration choice, not a clustering toggle for all Web Flow setups. For example, Spring Session Redis docs describe its own session serialization and namespaces; applications must still test compatibility with object graphs stored in sessions. See [Spring Session 3.2: Redis Configurations](https://docs.spring.io/spring-session/reference/3.2/configuration/redis.html).

Not every system needs the same session storage product. The goal is to prove the state path of your chosen architecture, including when one node loses its local memory.

## 5. Preparing Recoverable Data

### 5.1. Keep Models Small and Business-Meaningful

Simple model example:

```java
package example.webflow;

import java.io.Serial;
import java.io.Serializable;

public final class ApplicationDraft implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private String draftId;
    private String title;
    private long draftVersion;
    private String operationId;

    public String getDraftId() { return draftId; }
    public void setDraftId(String value) { draftId = value; }

    public String getTitle() { return title; }
    public void setTitle(String value) { title = value; }

    public long getDraftVersion() { return draftVersion; }
    public void setDraftVersion(long value) { draftVersion = value; }

    public String getOperationId() { return operationId; }
    public void setOperationId(String value) { operationId = value; }
}
```

A flow variable declaration might use:

```xml
<var name="applicationDraft" class="example.webflow.ApplicationDraft"/>
```

The model holds data required for the journey—never connections, HTTP requests, threads, streams, or service clients. For models with complex fields, inspect the entire referenced object graph; implementing `Serializable` on the outer class does not automatically make everything inside serializable.

### 5.2. Verify Every Scope

Under the default documented mechanism, data in flow/view/flash scopes must meet the corresponding serialization requirements; conversation scope must also be considered when sessions are replicated. See [Spring Web Flow: Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/).

A test dataset should include:

- A recently edited form value confirmed by the server.
- A stable draft identifier and draft version.
- View data required to persist while paused at a view-state.
- A conversation attribute shared between parent flow and subflow.
- An operation ID used for the final action.

Request scope lives only for a single request; never rely on data there expecting B to reconstruct it on a subsequent request. Uploaded files or temp paths on node A's disk need a separate policy, such as storing in shared storage and keeping only an appropriate identifier in the model.

Marking a field `transient` may silence serialization errors, yet that data will not survive restoration. Use `transient` only when an explicit reconstruction path exists and tests prove it works. Never assume `transient` fields are automatically re-autowired in arbitrary objects.

### 5.3. Two Serialization Layers May Exist

An execution snapshot may be Java-serialized inside a session attribute; the session store then serializes that attribute via another mechanism. Changing the session serializer to JSON does not automatically alter how inner Web Flow snapshots are built.

`SerializedFlowExecutionSnapshotFactory` creates snapshots using Java serialization and has its own restoration step. See [SerializedFlowExecutionSnapshotFactory 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html).

When deserialization errors happen, pinpoint whether they occur at the session layer, snapshot layer, or reloaded business data layer. Never swap serializers wholesale before knowing which layer failed.

## 6. The A → B Test Environment

```mermaid
flowchart LR
    C[Browser keeping same session] --> L[Load balancer, same origin]
    L --> A[Node A, separate process]
    L --> B[Node B, separate process]
    A <--> S[Session or repository per architecture]
    B <--> S
    A --> D[Database and business services]
    B --> D
    T[Test controller] -. routing, draining, fault injection .-> L
    T -. inspect process .-> A
    T -. observe .-> B
```

Setup prerequisites:

1. A and B are two independent processes; they do not share a static map or the test runner's heap.
2. Nodes run the same build in baseline tests with compatible configurations.
3. The browser accesses a single stable public origin, preserving cookies and realistic postback behavior.
4. You can observe which node handled a request, its build, and correlation IDs.
5. You can force traffic onto B and verify A was removed from service.
6. Test data is isolated per run to verify drafts, operation IDs, and side effects.

Node identity can be observed via logs or a test-environment response header. Never expose node names, execution keys, or internal states on production screens.

Do not arbitrarily switch browser URLs from host A to host B: cookie domains, paths, TLS, and CSRF can change and invalidate what the test measures. If intentionally testing direct node access, preserve equivalent HTTP context and document that test's limitations.

## 7. Baseline Test: Restoring a Paused Execution

### 7.1. Business Checkpoint

Example journey:

```text
enterApplicationDetails
  next → reviewApplication
reviewApplication
  edit → enterApplicationDetails
  confirm → confirmApplication → done
```

Test data:

```text
draftId = draft-failover-17
title = Node failover test application
draftVersion = 7
operationId = confirm-draft-failover-17
```

These are illustrative values. Parallel test suites must generate unique IDs per run rather than sharing fixed records.

### 7.2. Execution Steps

1. Route the test session to A, start a new flow, and confirm the launch request was handled by A.
2. Enter data, send `next`, receive the review page, and confirm displayed values are correct.
3. Capture a server-side checkpoint: logical conversation, active flow/state, data version, and root flow start count.
4. For "durably saved" tests, wait until the store confirms the checkpoint is persisted using an observable signal with a timeout.
5. Drain or stop A according to scenario; confirm subsequent requests go exclusively to B.
6. Keeping the same browser context and open view, fire an event for the paused execution, such as `edit`.
7. Confirm B resumes the exact conversation and returns to the edit step with expected data/version.
8. Edit data further, send `next` again, and verify the new checkpoint is saved by B.
9. Finish the journey and verify business side effects.

Step 8 is critical: reading a checkpoint on B does not prove B can persist subsequent updates. For session stores with dirty tracking, test nested attribute edits and confirm those updates reach the shared store.

### 7.3. Assertions to Prevent False Positives

| Assertion | Why Is It Needed? |
|---|---|
| Pre-failure request handled by A, post-failure request by B | Rules out tests that never actually switched nodes |
| Same logical conversation | Rules out silently starting a brand-new flow |
| No unexpected increase in root flow start count | Detects silent fallback restarts |
| Source state and post-resume transition match | Proves continuation from the exact pause point |
| Draft ID, values, and version match | Detects stale session/snapshot reads |
| Subflow stack intact if paused inside a subflow | Detects cases where only the root flow survived |
| B persists subsequent updates | Detects read-only integration bugs |
| Services/writes do not execute twice | Checks business safety across resumes |

Do not simply compare raw execution key strings before and after every step. The framework may mint new keys per checkpoint; what you must prove is that requests attach to the expected conversation and state history per contract, not that keys stay static.

## 8. Automating Tests with an Infrastructure Harness

Infrastructure controls should stay separate from business logic. The following is **pseudocode** whose function names describe capabilities the test suite must provide; these are not built-in APIs of Spring Web Flow, Playwright, or any cluster service.

```text
test restore_paused_execution_on_another_node:
    cluster.routeTestSessionTo(A)
    browser.openFlow("application")
    browser.fillDraft(uniqueDraftId, title, version)
    browser.signal("next")
    browser.expectView("reviewApplication")

    checkpoint = diagnostics.observeCurrentConversation()
    assert checkpoint.servedBy == A
    assert checkpoint.state == "reviewApplication"
    assert checkpoint.draftVersion == expectedVersion
    assert checkpoint.rootStartCount == 1

    storage.awaitCheckpointVisible(checkpoint, timeout)
    cluster.stopNode(A)
    cluster.awaitNodeUnavailable(A, timeout)
    cluster.routeTestSessionTo(B)

    browser.signal("edit")
    browser.expectView("enterApplicationDetails")

    restored = diagnostics.observeCurrentConversation()
    assert restored.servedBy == B
    assert restored.conversation == checkpoint.conversation
    assert restored.rootStartCount == 1
    assert restored.draftVersion == checkpoint.draftVersion
    assert browser.currentTitle() == title

    browser.changeTitle(updatedTitle)
    browser.signal("next")
    storage.awaitUpdatedDraftVersion(timeout)
    assert diagnostics.latestTitle() == updatedTitle
```

When building the harness, define which signal proves the checkpoint is visible on B: reading the persisted record, replication ack on the version, or an equivalent observation. Waiting a fixed number of seconds does not prove durability.

The harness needs finite timeouts and per-run cleanup. If the resume step fails, preserve enough traces and logs to classify the failure before cleaning up test data; never auto-restart a fresh flow to make the test appear to pass.

## 9. Separating Graceful Node Switch from Immediate Post-Response Crash

A test that always waits for replication to finish before injecting failure only proves the steady-checkpoint case. It can hide the system's data-loss window.

Include at least these separate scenarios:

| Scenario | Failure Injection Point | Question |
|---|---|---|
| Controlled switch | After checkpoint is confirmed saved | Can B restore durable state? |
| Crash right after response | Immediately after the user receives the response | Is an acknowledged change lost? |
| Crash mid-save | Between updating execution and finishing session save | Does the store contain missing or stale state? |
| Crash after business commit | Committed, yet response never reached client | Does retry create duplicates? |
| Node loss inside a subflow | Child flow paused | Are parent/child stack and input/output intact? |
| Session store outage | Store unreachable | How does the app degrade and recover per policy? |

In the crash-right-after-response scenario, do not insert a sync wait before the crash just to make tests pass consistently. Account for the race window's randomness and run enough iterations for your test goals, without replacing an understanding of your infrastructure's write path with blind retries.

Draining also needs precise definition. Finishing in-flight HTTP requests on A does not mean all flows finished, because users can pause at view-states for minutes. Resuming those flows still requires state preservation or policies keeping old nodes/sessions alive until expiration/completion.

## 10. Serialization and Version Compatibility

### 10.1. Testing from Small Layers Up to a Real Cluster

Three complementary testing layers:

1. Test models and object graphs with representative data to catch non-serializable references.
2. Test the real repository: create execution, pause, save, restore, and resume.
3. Test two separate processes with the target environment's real session/repository store, routing, and serializers.

The first layer is fast but never substitutes for later layers. Tests inside a single JVM can share beans, classloaders, static caches, or locks that B in a separate process will not have.

### 10.2. Rolling Deployments Need a Version Matrix

| Checkpoint Creator Node | Restoring Node | What Must Be Proven |
|---|---|---|
| v1 | v1 | Baseline recovery on same build |
| v1 | v2 | New build reads legacy state if contract allows |
| v2 | v1 | Rollback or reverse routing if planned |
| v1/v2 | Shared store | Namespace, serializer, and data formats remain compatible |

Watch for changes such as renaming model classes, fields, serial forms, state IDs, flow IDs, subflow IDs, expressions, and action beans. Keeping the same `serialVersionUID` does not guarantee business compatibility; successful deserialization can still populate wrong defaults or hit states missing in the new flow definition.

When compatibility between two versions cannot be guaranteed, enforce an explicit policy: pin old sessions to old nodes, drain by conversation lifecycle, version flows, or guide users to restart per product requirements. When separating namespaces or version pools, ensure routing knows which group a session belongs to; splitting stores alone causes new nodes to lose sessions.

### 10.3. Beans and Listeners After Restoration

On B, actions/services must run using B's configuration and resources. Never carry live connections or clients from A inside the model. For listeners, test post-resume behavior: security, observability, and resources re-established per config, not merely checking that form fields survived.

If using Faces, also check view state and postbacks according to the runtime's view-saving mechanism. If using Ajax, subsequent Ajax requests on B must process and render properly—not only full-page GETs.

## 11. Local Locks and Cross-Node Contention

A shared session does not automatically turn application locks into distributed locks. `JdkConcurrentConversationLock` is based on `ReentrantLock`, so it locks only within the JVM holding that lock instance; see [JdkConcurrentConversationLock Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/conversation/impl/JdkConcurrentConversationLock.html).

If A and B read two logical copies of a session and process the same execution simultaneously, verify whether your architecture actually coordinates those requests. Serializing a lock object does not make two JVMs share an active lock.

Contention tests should drive two requests to the same point using a test barrier or latch:

```text
A receives confirm for draft D, operation O.
B also receives confirm for draft D, operation O.
Release both requests at the chosen barrier.
Verify:
  - number of persisted records;
  - final state/version;
  - result of each request;
  - number of outbound notifications or external transactions triggered.
```

Repository locks (if any) and business-operation idempotency are two distinct layers of defense. For critical actions, enforce anti-duplication at the appropriate data/service boundary, such as a unique constraint on `operationId` or designed version checks.

Never conclude "only one request succeeded" if the other request timed out after already persisting data. Always inspect durable records and external system states.

## 12. Lost Executions and Safe Business Recovery

If a snapshot expires, gets evicted due to limits, or the session becomes invalid, B may fail to find the execution even when node-switching infrastructure works properly. This differs from "B cannot read a valid session".

`DefaultFlowExecutionRepository` supports snapshots and retention limits; disabling snapshot copies also alters assumptions around back history. See [DefaultFlowExecutionRepository Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html).

Example limit configuration (not enabling replication):

```xml
<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10"/>
</webflow:flow-executor>
```

The numbers are examples for testing limit behavior. They do not guarantee suitability for every application's load or Back navigation behavior.

When an execution cannot be restored, verify the application:

- Identifies the error accurately and presents the designed outcome.
- Never mistakenly resumes a different draft belonging to the user or another execution.
- Never silently repeats an already committed operation.
- Can reload a durable draft if product policy allows, with re-verified authorization.
- Clearly distinguishes restarting a journey from resuming the original execution.

If A committed successfully and then lost the response, never use an old snapshot to infer the business action didn't happen. Retries must check outcomes by stable business key; flow scope is never the sole source of truth for committed data.

## 13. Measuring Recoverability and Operational Cost

### 13.1. Metrics to Separate

| Metric | Definition |
|---|---|
| Failover switch time | From fault injection until the first valid request served by B |
| Restore latency | Time to read and reconstruct the execution on the receiving node |
| First post-failover request latency | Includes routing, restore, action, and render |
| State loss level | Confirmed version/content before failure vs. after restoration |
| Correct resume rate | Successful resumes of exact execution and data over total in-scope switches |
| Restart/fallback rate | Times a fresh flow had to launch instead of restoring the execution |
| Storage cost | Session/snapshot size, serialization time, and store write time |
| Duplicate side effects | Business actions executed more than once after failure/retry |

If using RTO and RPO terms, state explicitly whether measurement scopes conversation state or business data. Zero database RPO does not prove a form change just acknowledged by the server survives node loss.

Measure both the first request on B and subsequent requests. B may pay warm-up costs for caches/templates or connection pools, while restoration is only part of total latency.

### 13.2. Capacity Estimation

An approximate model for snapshots:

```text
Logical snapshot capacity
  ≈ active sessions
    × average executions per session
    × average retained snapshots per execution
    × average snapshot size
```

Then add conversation scope, metadata, other session object graphs, indexes, serializer overhead, and store replication factors. This is a capacity estimate, not an exact formula for every repository; some parts may be shared or encoded differently.

Measure across small forms, large forms, result lists, subflows, and attachments under real policies. Never measure a single two-field DTO and extrapolate to all journeys.

### 13.3. Observability Without Bloating Metrics

Diagnostic logs may include protected correlation IDs, node, build version, flow/state, and restore error type. Metrics should use bounded-cardinality labels such as flow and outcome category; avoid putting raw session IDs, execution keys, or draft IDs as labels on every request.

Test reports should record topology, build versions, serializers, storage config, fault injection points, checkpoint/version, before/after nodes, and side effects. Never declare success from a single page screenshot on B.

## 14. Failure Diagnosis Table

| Symptom | Investigation Path |
|---|---|
| B restarts flow from the beginning | Fallback restart triggered, missing conversation, or session not linked properly |
| B cannot find key | Storage backend, namespace, TTL, execution/snapshot limits, cookies, and routing |
| B sees stale data | Replication lag, flush timing, attribute dirty detection, concurrent overwrites |
| Deserialization error | Classpath, model version, serializer, or incompatible object graph |
| Reads successfully but fails to resume | State/subflow definitions, action beans, and transient fields not restored properly |
| Root intact but subflow lost | Session stack, subflow registry, and conversation scope |
| Works only on same version | Rolling deployment compatibility incomplete |
| A → B works, B → A fails | Misaligned node configs or B not saving updates properly |
| Two requests create duplicate records | Lock is local-only or missing business-layer guard |
| Works initially, fails under high load | Session capacity, TTL, evictions, bandwidth, and store latency |
| Cookie preserved yet wrong user | Broken session/identity binding or shared data outside scope |

Cookies do not have to remain byte-for-byte identical in every architecture: security mechanisms may rotate session IDs. The proper assertion is matching identity and conversation via valid mechanisms, not forcing the runtime never to rotate IDs.

## 15. Practice Exercise and Completion Criteria

Perform in a test environment with two independent nodes:

1. Build a journey with at least two view-states, a versioned model, and an operation ID.
2. Demonstrate that sticky sessions with state only on A do not guarantee restoration when A fails.
3. Configure or use the environment's session/repository persistence, then run the steady-checkpoint A → B test.
4. Verify B writes new edits, then test switching B → A or to a fresh process.
5. Run a scenario paused inside a subflow and an Ajax/Faces scenario if your app uses them.
6. Run an immediate post-response crash separately from the steady-checkpoint test.
7. Test committed-but-response-lost and confirm retries create no duplicates.
8. If rolling deployments apply, test every version pair permitted by your operations plan.

Acceptance criteria:

- Evidence exists that requests genuinely switched to a separate process, not merely renamed nodes in tests.
- Executions either resume accurately or report fallback cleanly; never conflate the two.
- State, confirmed data, versions, and subflow stacks are verified within scope.
- Session/repository and required runtime parts are restored through the real path.
- Subsequent writes on the new node are verified.
- Concurrency is tested, or explicit gaps are documented.
- Business side effects do not duplicate in committed scenarios.
- Report documents topology, versions, fault points, and verified timing/state-loss bounds.

A flow's ability to survive server failover results from coordinating conversation state, storage, routing, application versions, and business rules. Only when the new node resumes the exact journey and preserves everything already confirmed to the user does a test prove execution recovery under your contract.
