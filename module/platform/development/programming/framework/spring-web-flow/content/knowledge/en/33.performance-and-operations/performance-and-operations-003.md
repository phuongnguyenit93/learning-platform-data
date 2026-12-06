# Limiting Open Flows and Retained History in Spring Web Flow

## 1. Context: Why Can a Multi-Step Form Consume Significant Resources?

**Spring Web Flow (SWF)** models web journeys using `state`, `event`, `transition`, and `subflow`. A running instance of a journey is called a **flow execution**. While a user is in a `view-state` filling out a form, Web Flow needs to retain state across HTTP requests: data in `flowScope`, `viewScope` state, navigation information, and objects placed into scopes by the application.

In a booking application, a user might open a service-selection flow in one tab, a payment flow in a second tab, and then return to the first tab several minutes later. Meanwhile, the browser may retain multiple URLs corresponding to prior state versions to support the **Back** button. Without limits, data retained in sessions and repositories can grow, especially when flows hold large DTOs, heavy resources, or overly long history.

**Limiting open flows and retained history** is a **performance and operational** decision with direct impact on user experience, backward navigation, memory usage, and handling of expired flows.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **HTTP session**, **conversation**, **flow execution**, **flow definition**, **flow execution key**, and **history snapshot**.
2. Accurately explain the two settings `max-executions` and `max-execution-snapshots`: unit of limitation, behavior when exceeded, and impact on browser history.
3. Configure these limits via Spring Web Flow XML or Java builders for your running version.
4. Budget memory consciously for execution and snapshot counts; evaluate the trade-off between back-navigation and operational cost.
5. Test multiple tabs, launching new flows, Back/Refresh, session timeouts, ended flows, and concurrent requests.
6. Establish monitoring metrics and a process to adjust thresholds when user load changes.

The scope of this lesson is **execution lifecycle and history management**. It complements other topics on form binding/validation, scopes/sessions, Spring MVC integration, testing, and error recovery; it does not replace transaction handling or business data protection.

## 2. Distinguishing Easily Confused Concepts

| Concept | Meaning in SWF | Example |
|---|---|---|
| **Flow definition** | Blueprint of a journey: states, transitions, actions, subflows. | The `checkout` definition declared in XML. |
| **Flow execution** | A running instance of a definition, with its own data and state. | User starts `checkout` at 10:00, creating execution A. |
| **Top-level flow** | A journey launched externally. | Checkout opened via user URL. |
| **Subflow** | Flow invoked from a `subflow-state`, participating in the caller's execution/conversation. | Address entry step called from checkout. |
| **HTTP session** | Web session managed by the container, usually linked to a session cookie. | The same browser session can open multiple executions. |
| **Conversation** | Multi-request interaction unit managed by `ConversationManager` to retain an execution. | Conversation holds data and state of an active flow. |
| **Flow execution key** | Key identifying state stored in the repository, used to resume the flow. | Key embedded in the URL of an open journey. |
| **Snapshot** | Saved state capture at a point in an execution to enable going back. | Capture before transitioning from `enterDetails` to `review`. |

One **flow definition** can have many concurrent **flow executions**. When a child definition is invoked via `subflow-state`, do not assume it is a new top-level flow launch or count it as an independent tab. Similarly, a **tab** does not equal an **execution**: two tabs can share the same execution URL if the user duplicates a tab or copies the URL.

SWF documentation describes the repository storing executions by `FlowExecutionKey`, while `ConversationManager` manages the underlying conversations. Both limit settings apply to **retained executions** and **snapshots inside each execution**, not the total number of XML files or HTTP requests.

```mermaid
flowchart TB
    S["User's HTTP session"] --> E1["Flow execution A: checkout"]
    S --> E2["Flow execution B: checkout"]
    S --> E3["Flow execution C: support"]
    E1 --> H1["Snapshots A.1 → A.2 → A.3"]
    E2 --> H2["Snapshots B.1 → B.2"]
    E3 --> H3["Snapshot C.1"]
    L1["max-executions"] -. "Limits total executions in session" .-> S
    L2["max-execution-snapshots"] -. "Limits history per execution" .-> H1
```

This diagram is conceptual; actual snapshot counts may differ depending on how the repository creates and retains snapshots in a specific version/configuration.

## 3. Two Core Limits

### 3.1. `max-executions`: Number of Retained Flow Executions in a Session

In the *Tuning Flow Execution Persistence* section, Spring Web Flow allows declaring:

```xml
<webflow:flow-execution-repository max-executions="5" />
```

According to the SWF 3.0.x and 4.0.x reference documentation:

- This limit is **per user HTTP session**, not per flow definition.
- The limit applies across **instances of all flow definitions** managed by the corresponding repository/executor configuration.
- When the allowed execution count is exceeded, **the oldest execution is evicted** to make room for the new execution.
- A request using the key of an evicted execution can no longer resume as before.

**Illustrative example:** set `max-executions="3"`. The user sequentially launches three independent flows: checkout A, support B, checkout C. Then launches checkout D. With the default repository, the system retains the three most recent executions under the oldest-eviction policy; A can no longer be resumed via its old key.

| Action | Executions Still Retained After Action | Notes |
|---|---|---|
| Open checkout A | A | 1/3 executions. |
| Open support B | A, B | 2/3 executions. |
| Open checkout C | A, B, C | 3/3 executions. |
| Open checkout D | B, C, D | A is the oldest execution and is evicted. |
| Return to tab A | No guarantee of resuming A | Depending on handler configuration, the request may fail or trigger a recovery policy. |

**This limit is not a per-flow-ID quota.** If an application wants "at most one checkout per user while allowing multiple support flows", `max-executions` alone cannot express that rule. You need custom lifecycle/business checks and must assess the impact on the conversation manager.

Also distinguish **launching a new execution** from **sending another event within an existing execution**. Clicking Continue, navigating back inside the flow, or refreshing the page does not automatically create a new execution; inspect actual execution URLs and requests before concluding why the limit was hit.

### 3.2. `max-execution-snapshots`: Number of History States per Execution

The second setting:

```xml
<webflow:flow-execution-repository max-execution-snapshots="30" />
```

This limit applies **per flow execution**, not total snapshots across all users.

- A positive value, such as `12`, caps the number of history snapshots retained by the repository for a single execution.
- `0` **disables history snapshot creation**. SWF documentation warns that navigating Back to an unsaved snapshot key will not work.
- `-1` **allows unlimited snapshots** within this repository. Only consider this if appropriate lifetime and resource controls are in place.

An execution can produce multiple snapshots as steps are processed and execution URLs change. Retaining older snapshots lets **browser Back** return to a saved state. However, snapshots are **not** transaction history, not an audit log, and do not guarantee "undoing" actions already written to the database.

Example:

```text
Execution checkout A
  snapshot 1: enterItems
  snapshot 2: enterAddress
  snapshot 3: chooseDelivery
  snapshot 4: review
  snapshot 5: review after edit
```

If at most three snapshots are kept, keys pointing to older state captures may no longer work. Which snapshot gets evicted and when snapshots are taken must be verified against your actual repository/version; do not treat the example above as a byte-for-byte description of the algorithm.

### 3.3. Comparing Both Settings in One Table

| Property | `max-executions` | `max-execution-snapshots` |
|---|---|---|
| Scope of application | Per HTTP session | Per flow execution |
| What does it govern? | Number of retained executions/conversations | Number of history snapshots per execution |
| When limit is reached | Evicts the oldest execution to accept the new one | Older history may be evicted, unrecoverable via old key |
| Primary impact | Concurrent flows, multiple tabs, session memory | Back button, history, snapshot cost |
| Can it be set to 0? | Check builder/repository contract per version; do not use 0 as a "kill all flows" setting | Yes: 0 disables history snapshots |
| Can it be set to -1? | `SessionBindingConversationManager` supports `maxConversations=-1`, but check XML/builder support; do not apply blindly | Yes: -1 means unlimited snapshots |
| Replaces session timeout? | No | No |

The SWF 3.0.1 API docs for `SessionBindingConversationManager` note a **default of `maxConversations=5`**; `DefaultFlowExecutionRepository` notes a **default of 30 snapshots**. These are published defaults for those implementations/versions, **not a guarantee that every custom repository or future version behaves identically**. In tightly controlled systems, declare thresholds explicitly and verify the runtime instance.

## 4. Configuring via XML and Java

### 4.1. XML in the Spring Application Context

For example, a booking system might allow four concurrent executions and keep 12 snapshots per execution:

```xml
<!-- Place in a Spring configuration file with a valid webflow namespace -->
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">

    <webflow:flow-execution-repository
        max-executions="4"
        max-execution-snapshots="12" />

</webflow:flow-executor>
```

The numbers `4` and `12` are **learning examples**, not ready-made production recommendations. The XML must live in a **Spring application context** with the `webflow` namespace and matching `flowRegistry`; do not put `<webflow:flow-executor>` inside a flow definition rooted at `<flow>`.

Do not confuse these limits with other settings:

- `session-timeout` is controlled by the servlet container for HTTP session lifetime.
- `<view-state>` and `<transition>` control state-transition behavior.
- `redirect-in-same-state` controls redirects when re-rendering the same state, not snapshot limits.
- `max-executions` and `max-execution-snapshots` belong to the **flow execution repository**.

Changing numbers in XML may not take effect on the server if the application has multiple Spring contexts, multiple flow executors, or a custom executor. Always verify **the actual bean handling flow requests**.

### 4.2. Java Configuration via `FlowExecutorBuilder`

SWF documentation illustrates the two equivalent settings in Java:

```java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .setMaxFlowExecutions(4)
            .setMaxFlowExecutionSnapshots(12)
            .build();
}
```

This is a **configuration snippet** following SWF's `AbstractFlowConfiguration` subclass pattern, where `getFlowExecutorBuilder(...)` and `flowRegistry()` exist. If your project does not extend that configuration base class, create the builder/bean using the appropriate API instead of copying the method verbatim expecting it to compile.

The essential part is these two lines:

```java
.setMaxFlowExecutions(4)
.setMaxFlowExecutionSnapshots(12)
```

They affect the **repository created by the builder for that executor**, and do not configure limits for any other executor in the application. When upgrading from SWF 2.5 to 3/4, verify method signatures against the actual version and load the application context to detect redundant, overridden, or unused configuration beans.

### 4.3. Connection to `SessionBindingConversationManager`

In the default session-backed implementation, `SessionBindingConversationManager` manages conversations. Its API exposes `setMaxConversations(int)` and explains that when exceeded, the oldest conversation ends; `-1` removes the limit on that manager.

This helps explain the internals of the executions limit, but **you should not instantiate a new conversation manager and assume the executor uses it**. When building a custom repository/executor, verify the exact wiring among `FlowExecutor`, `FlowExecutionRepository`, and `ConversationManager`.

Conceptual hierarchy check:

```text
FlowExecutor
   └── FlowExecutionRepository
         ├── snapshot policy (max-execution-snapshots)
         └── ConversationManager
               └── session conversation policy (max conversations)
```

**Naming caution:** the repository limit in the docs is `max-executions`, whereas the property on `SessionBindingConversationManager` is `maxConversations`. The two concepts are related in the default session implementation, but should not be treated as strictly identical across custom repositories.

## 5. Balancing Back/Refresh Experience and History Cost

### 5.1. When Snapshots Are 0

Per the reference guide, setting:

```xml
<webflow:flow-execution-repository
    max-executions="3"
    max-execution-snapshots="0" />
```

disables history snapshot creation. A user who moved from `step1` to `step2` may click Back to return to a URL carrying an **old history key**. Because the repository does not retain the snapshot that key points to, the system cannot restore the corresponding state. Depending on the adapter and `FlowHandler`, the application may show an error, redirect, or restart the flow; you cannot promise that the Back button will work normally.

This can be a reasonable choice for a short wizard with an explicit **Back** button implemented **via a transition** that does not rely on browser history. However, you must specifically test Back, Refresh, and multi-tab behavior, since browser behavior still exists even when the application retains no snapshots.

**Do not equate a `transition on="back"` with the browser's Back button.** A form button fires a new event inside the execution; browser Back may request an old URL containing an old execution key. The two actions affect the repository differently.

### 5.2. When Snapshots Are Too Low

Suppose a checkout flow has eight steps and allows stepping back multiple times. If only `max-execution-snapshots="2"` is kept, the user may be unable to return to a page from three or four renders ago. A snapshot can be created when a flow re-enters the same state or during intermediate interactions; thus **XML state count does not equal snapshot count**.

Misbehavior often surfaces only when:

- Form validation errors cause the same view to re-render.
- Ajax or state-updating events add processing turns.
- Users navigate back and forth repeatedly.
- Users use browser Back/Forward.
- Users keep an old tab open while another tab advances the execution.

You must measure **the actual snapshots generated along real user paths** before picking a limit.

### 5.3. When Snapshots Are Unlimited

With `max-execution-snapshots="-1"`, the repository imposes no snapshot count threshold per execution. If sessions live long and flows involve many interactions, snapshot memory/cost can grow over time.

Consequences to investigate:

- Rising heap usage and heavier garbage collection.
- Large serialized sessions/snapshots leading to encode/decode or replication latency.
- Distributed session stores consuming more capacity/bandwidth.
- An execution in an abandoned tab continuing to hold large objects across many snapshots.
- Deployments, restarts, or failovers becoming harder when sessions must deserialize objects from older versions.

**Do not use `-1` as a "quick fix for the Back button" without measuring resources and bounding session lifetime.** Evaluate whether full browser history is truly required or if business transitions back to prior states suffice.

## 6. Special Case: Multiple Tabs and One HTTP Session

A user may open the following tabs in the same session:

```text
Tab 1: /checkout             -> launches checkout execution A
Tab 2: /support/new          -> launches support execution B
Tab 3: /checkout             -> launches checkout execution C
Tab 4: copy URL from Tab 1   -> may resume execution A
```

There are four tabs here, yet possibly only three **executions**. Tab 4 shares execution A, so both tabs can mutate the same `flowScope`, `viewScope`, or snapshot history depending on the URLs and events they submit.

| Symptom | Likely Cause | What to Check |
|---|---|---|
| Opening a new tab breaks the oldest tab | Hit `max-executions` and the oldest execution was evicted | How many new executions were actually launched in the session |
| Duplicating a tab and entering different data | Both tabs may share the same execution | Execution key, event ordering, locking, model state |
| Back works in tab 2 but not in tab 1 | Older snapshot in tab 1 was evicted | Key/snapshot history and snapshot limit |
| Flow A ends, tab B stays open | B may be a separate execution or the same execution | How it was launched, URL, and end-state |
| Rapid sequential POSTs fail | Lock contention or state changed between requests | Conversation lock, timeouts, per-execution traces |

Distinguish at least two "multi-tab" patterns in testing:

1. **Independent launches:** each tab hits the flow-start URL, creating separate executions. This exercises `max-executions`.
2. **Shared execution URL:** two tabs resume the same execution. This exercises **state synchronization, snapshots, locking, and business safeguards**; execution caps do not resolve data conflicts between them.

If there are write actions such as `confirmPayment` or `submitOrder`, handle **idempotency** in the service/database to prevent duplicate writes. Snapshot history is not a database transaction rollback and does not guarantee double-submit protection.

## 7. Limits Do Not Replace Lifecycle and Cleanup

Configured limits are **thresholds**, not a mechanism to clean up all objects the moment a user stops looking at a page.

Lifecycle to observe:

```mermaid
flowchart TD
    Start["Launch flow"] --> Active["Execution active in repository"]
    Active --> Next{"Event"}
    Next -->|next / back / review| History["Save state per snapshot policy"]
    History --> Active
    Next -->|completed / cancelled| Done["End-state, release execution per lifecycle"]
    Active --> Limit{"Launch more flows in same session"}
    Limit -->|Hit max-executions| Evict["Evict oldest execution"]
    Active --> Timeout["Session timeout / invalidate"]
    Timeout --> Cleanup["Clean up conversations per session lifecycle"]
    Evict --> Stale["Old key can no longer resume normally"]
```

Different scenarios:

- **End-state:** the flow reaches a valid termination state; the business service can persist results. SWF releases the execution according to repository lifecycle.
- **Cancel:** should have an explicit transition to a meaningful end-state and perform cleanup when needed. Never rely on the user closing a tab to trigger a cancellation action.
- **Session timeout/logout:** the servlet container or security layer ends the session; conversations stored in the session also end. Choose realistic timeouts, especially for long forms.
- **Eviction due to limit:** an execution is dropped to make space for a new one. This is a **state-storage decision**, and does not guarantee business compensation or `on-end` actions will run normally.
- **Server restart/failover:** if sessions/repositories are not persisted or cannot be deserialized, flows can be lost even before hitting limits.

In particular, **never place mandatory logic** (refunds, releasing bookings, emitting business events) solely inside a "user clicks Cancel" handler. Users can close tabs, hit session expiration, or be evicted; valuable resources require **TTLs, transactions, or service-side cleanup jobs**.

### 7.1. Scopes and Serializability

In the default session-backed implementation, data retained in `flowScope`, `viewScope`, and `conversationScope` can contribute to snapshot/session size. Long-lived objects should be reasonably sized and serializable if required by the repository/snapshot/session store.

Avoid storing directly:

- Very large query results or entire Hibernate object graphs with unnecessary lazy associations.
- `InputStream`, open connections, `EntityManager`, or non-serializable runtime resources in long-lived scopes.
- Images, whole uploaded files, or large binary payloads.
- Sensitive data unnecessary for subsequent steps.

Usually it is best to keep IDs/references and compact form DTOs, reloading details via a service when needed. If a view needs a list of 100,000 products, storing the entire list in `flowScope` inflates retained cost without making state transitions any clearer.

## 8. Reasoning About Memory Cost: Estimation Model

Let:

- `U` = number of concurrently active user sessions.
- `E` = average or configured maximum executions kept per session.
- `H` = average or configured snapshots kept per execution.
- `B` = **average incremental retained cost** of one snapshot, after accounting for repository snapshot style and object sharing.
- `C` = base cost of each conversation/execution (excluding snapshots).

A simple reference model:

```math
M_{\text{retained}} \approx U \times E \times (C + H \times B)
```

This is a **budgeting model**, not a formula guaranteed by Spring Web Flow. Actual cost depends on:

- Whether snapshots are serialized/copied, and how the snapshot factory builds captures.
- Whether objects are shared or duplicated.
- Size of `flowScope`, `viewScope`, model graphs, and validation messages.
- Session replication, distributed caches, compression, and classloader overhead.
- Container/JVM overhead, GC, session metadata, and the rest of the application.

For instance, with `U=2,000` sessions, limits `E=4` and `H=12`, the simple product ceiling of **snapshot slots** is `2,000 × 4 × 12 = 96,000` slots, before accounting for actual creation, eviction, end-states, and session timeouts. It does not mean the JVM holds 96,000 full copies or that every snapshot is the same size; **you must measure**.

Effects of adjustments:

| Adjustment | Resource Trend | UX Impact |
|---|---|---|
| Increase `max-executions` | Can hold more executions/DTOs/conversations per session | Less flow loss when opening multiple concurrent journeys |
| Decrease `max-executions` | Lowers ceiling on concurrent executions | Older tabs become invalid sooner after launching more flows |
| Increase `max-execution-snapshots` | Can retain deeper history per execution | Back to older states works further back |
| Decrease `max-execution-snapshots` | Can reduce snapshot footprint/serialization cost | Distant browser Back more likely hits an evicted key |
| Set snapshots = 0 | Significantly lowers history-snapshot copy cost | Browser Back relying on old execution keys is unsupported |
| Increase HTTP session timeout | Abandoned executions live longer | Slow form users time out less often, but retained memory rises |

Lowering thresholds is no substitute for measuring memory. If a `flowScope` holds a 20 MB file, even a single execution can be too heavy.

## 9. Choosing Configuration Values from Real Data

No single threshold fits every application. A 2-step lookup form has different needs than a 10-step checkout with validation, Ajax, and frequent back-navigation.

### 9.1. Three Illustrative Profiles

| Profile | Example max-executions | Example max-execution-snapshots | UX Constraints to Test |
|---|---:|---:|---|
| Exclusive single journey per session | 1 | 0 | Only one execution; browser Back via old keys may not work |
| Short wizard allowing a few parallel tasks | 3 | 8 | Holds a few executions; deep Back may not work |
| System needing relatively deep history | 5 | 30 | Uses more memory; must measure under growing load |

These numbers are solely for **comparing trade-offs**. For production, the team needs user behavior data, Back/Forward requirements, average postback/validation counts, session sizes, concurrent session counts, and application SLOs.

### 9.2. Threshold Selection Process

1. **Measure behavior:** independent executions/session, tab counts, flow duration, Back frequency, postbacks per flow, peak snapshot counts.
2. **Record baseline:** heap after GC, retained session bytes, GC pauses, resume/postback p95/p99 latency, and stale execution key rate.
3. **Classify UX:** is true browser Back required, or are transition-based back buttons used? Are multi-tab journeys mandatory?
4. **Pick a candidate limit pair:** e.g., test `3/12` in staging instead of `5/30`; do not evaluate solely on bytes saved.
5. **Run regression tests:** happy path, validation, cancel, back/forward, multi-tab, session timeout, load, and business idempotency.
6. **Load test:** production-like session counts, long-lived states, subflows, Ajax, then compare footprint and errors.
7. **Monitor post-deploy:** watch expiration/eviction rates and user feedback; if regressions occur, use your prepared configuration rollback plan.

A 5-state flow can produce far more than 5 snapshots due to back/forward, validation errors, re-renders, or same-state interactions. **Do not set H equal to the number of XML states.**

## 10. Testing Limits with Realistic Scenarios

### 10.1. Per-Session Execution Limit Test Case

Set an example limit `max-executions=2`, then simulate:

1. Launch booking flow A in HTTP session S, record execution key A.
2. Launch support flow B in the **same session S**, record key B.
3. Launch booking flow C in the **same session S**, record key C.
4. Attempt to resume A with the saved key; record the exact result (error, redirect/restart, or recovery page).
5. Resume B and C; confirm surviving executions retain separate models.
6. Repeat with a **new session S2** to confirm quotas are isolated per user.

Key point: each **new launch** must genuinely start a top-level execution, not a POST inside flow A. The test must preserve session cookie S across requests. Also, if the application has multiple flow executors/repositories, verify whether they share the same conversation manager/session container.

### 10.2. Snapshot History Test Case

Set `max-execution-snapshots=3`:

1. Launch an execution, record the key returned after the first render.
2. Step forward and back/edit several times to build enough history.
3. On each render, record the **actual execution key returned** (do not guess keys).
4. Test stepping Back once while the key is still within history.
5. Test stepping Back to an older key beyond retention capacity; record application behavior.
6. Repeat with `max-execution-snapshots=0`; verify the handling policy for old Back keys.
7. Test Ajax/validation re-renders to observe their impact on snapshot counts in your running version.

Do not assume every POST creates exactly one snapshot. Inspect logs/traces or repository state in your **actual SWF version**, because snapshot creation timing can depend on redirects and request types.

### 10.3. Test Matrix

| Case | Condition | Expected Outcome to Prove |
|---|---|---|
| E01 | Launch N distinct flows in the same session, N = max | Executions are retained with independent models if launched separately |
| E02 | Launch flow N+1 | Oldest execution is evicted per default repository behavior |
| E03 | Launch in a different session | Does not count against the first session's quota |
| E04 | Duplicate tab with the same execution URL | Observes same execution; handles conflicts and state properly |
| E05 | End-state `completed` | Execution ends; data cleaned up per lifecycle |
| E06 | Cancel from an invalid form | Cancel actually ends the flow without being blocked by validation |
| H01 | Back within retained snapshot window | Restores prior state as designed |
| H02 | Back to an evicted snapshot | Expected error/recovery behavior, no duplicate business writes |
| H03 | snapshot=0 | Browser history to old keys cannot restore as before |
| H04 | Validation error then retry | Form, messages, and snapshots do not unexpectedly lose data |
| O01 | Session expired then old POST | Reasonable recovery, clear message, no information leakage |
| O02 | Two concurrent POSTs on one execution | Consistent lock and state, no double-submit |
| O03 | Failover/rolling deployment | Session/flow recovery follows documented policy |
| P01 | Load increasing concurrent sessions | Heap/GC, serialization latency, p95/p99 measured |

**Note on servlet handlers:** Spring MVC integration documentation notes that the default `FlowHandler` may handle `NoSuchFlowExecutionException` by restarting the flow, whereas other errors may propagate to the exception-handling infrastructure. Therefore, **do not assert a fixed HTTP status code** for all stale keys without knowing the exact adapter, handler, and custom exception resolver in use. Tests must assert the product's chosen behavior.

### 10.4. Pseudocode Example for Web Tests

```text
session = newHttpSession()

keyA = launch("/booking", session)
keyB = launch("/support", session)

assertActive(keyA, session)
assertActive(keyB, session)

keyC = launch("/booking", session)  # max-executions = 2

assertCanResume(keyB, session)
assertCanResume(keyC, session)

response = attemptResume(keyA, session)
assertFollowsConfiguredRecoveryPolicy(response)
assertNoDuplicateBusinessWrite()
```

This is pseudocode to illustrate sequence. In SWF/Spring MVC integration tests, use an appropriate test client, extract URLs/keys from HTML/redirect responses, and pass the same session; do not hardcode strings like `e1s1` assuming they represent keys across every version.

## 11. Monitoring and Operating When Raising/Lowering Limits

### 11.1. Recommended Metrics

| Metric | Why It Is Needed | Possible Measurement Source |
|---|---|---|
| Active flow executions/session | Understand how many executions users typically hold | Listener/repository instrumentation or app-level stats |
| Snapshot count/execution | Compare actual H against threshold | Repository instrumentation / supporting tests |
| Executions evicted by limit | See if lowering E drops forms too often | Custom metrics/logs around repository/conversation manager |
| Stale execution key / recovery | Measure impact of Back / old tabs | Exception/handler metrics, logs |
| Session size / retained bytes | Estimate footprint | Session store, serialization tests / heap profiling |
| p95/p99 resume/postback latency | Detect slow serialize/restore or lock contention | Tracing and HTTP metrics |
| Heap after GC / GC pauses | Detect memory pressure | JVM metrics / JFR |
| Session timeout / logout / failover | Isolate flow loss from non-quota causes | Container/security/deployment metrics |
| Business double-submit / retries | Ensure history errors do not cause duplicate writes | Service/database idempotency metrics |

**Do not assume SWF emits all of these metrics out of the box.** Most require application instrumentation, listeners, tracing, or JVM/container metrics. When adding metrics, avoid using `flowExecutionKey`, session ID, user ID, or form contents as **labels**, as they cause high cardinality and data leaks. Prefer aggregates by flow type, environment, and error category.

### 11.2. When Should Limits Be Adjusted?

Operational warning signs:

- **Stale keys spike after a config change:** check execution cap and snapshot cap; distinguish from session timeouts or rolling deploys.
- **Heap/GC grows with user count:** measure scope and snapshot size; consider lowering H, lowering E, or shrinking models.
- **Users report "Back loses data":** reproduce with browser history, log execution keys per step, check snapshot retention, and avoid blindly setting H to unlimited.
- **Multiple tabs reset to the start page:** verify how many executions were launched in the same session and check eviction policy.
- **App occasionally stalls on POST:** check contention on conversation locks, serialization cost, and downstream services; do not assume snapshot caps are the sole cause.
- **Staging works fine but production fails:** check sticky sessions/session replication, repository configuration, load balancer, and runtime versions.

### 11.3. Runbook for Lost-Flow Incidents

A concise procedure:

1. Identify time, flow ID, route, state, and event type involved; avoid collecting unnecessary sensitive form data.
2. Check the exact error: `NoSuchFlowExecutionException`, expired conversation, old snapshot key, lock timeout, security/session expiration.
3. Compare actual execution and snapshot counts against the two configured limits on the **running executor**.
4. Distinguish quota eviction, Back/history failure, timeout, and deployment/failover.
5. Check whether the user had multiple tabs sharing one execution or multiple independent executions.
6. Verify the service does not write duplicate transactions before restarting the flow.
7. Provide a clear recovery message: ask to restart, preserve saved drafts if available, or resume according to product policy.
8. If changing limits, re-test in staging with long sessions, Back, and load; prepare a config rollback.

In the UI, never expose raw execution keys, stack traces, or internal conversation details. Phrase errors in user-understandable terms with appropriate recovery steps.

## 12. Common Misconceptions

**Misconception 1 — "`max-executions` is the number of flow definitions that can be declared."** False. It limits running executions in a session/repository, not XML files or flow types.

**Misconception 2 — "Opening four tabs definitely creates four executions."** Not always. Duplicate tabs may share the same execution URL; inspect keys and new launches.

**Misconception 3 — "`max-execution-snapshots=0` means flows cannot continue."** Inaccurate. This setting disables history snapshots; flows are still designed to proceed through active requests. The issue is that old browser Back history keys are not retained for restoration.

**Misconception 4 — "Increasing snapshots guarantees Back will undo transactions."** False. Snapshots are flow state data, not a database rollback or idempotency mechanism.

**Misconception 5 — "Limits of 5/30 are always optimal."** These are common values from documentation/API defaults, not sizing results for every application. Measure based on users, flow duration, and resources.

**Misconception 6 — "As long as the session is alive, every old tab remains valid."** No. Executions or snapshots can be evicted before the session times out.

**Misconception 7 — "When a user closes a tab, the server definitely knows and runs `on-end`."** Browsers do not guarantee sending a termination event, so business logic needs its own TTL/cleanup policies.

**Misconception 8 — "Increasing `max-executions` fixes double-submits."** No. Multiple POSTs on the same execution and duplicate writes are concurrency/idempotency issues.

## 13. Practice Exercise

### Scenario

The `booking-portal` application has flows `chooseTrip`, `booking`, and `payment`. Users typically open one or two journeys concurrently, with some opening three or four tabs. The `booking` flow has 7 states and an application **Back** button in addition to browser Back. The system uses Spring MVC with SWF and container-managed sessions.

Your task is to evaluate two options:

- **Option A:** `max-executions=2`, `max-execution-snapshots=0`.
- **Option B:** `max-executions=5`, `max-execution-snapshots=20`.

### Requirements

1. Draw a diagram illustrating a session containing `booking A`, `chooseTrip B`, and `payment C`. For each option, explain which execution may be evicted when launching C.
2. Explain the difference between a flow `back` event and browser Back after three state transitions, especially with `snapshot=0`.
3. Write the XML declaring each option using `<webflow:flow-execution-repository>`.
4. Propose five tests: launch N+1, Back to an old key, validation error, duplicate tab, session timeout.
5. Design a way to measure retained memory and p95 latency under concurrent load; avoid treating every snapshot as a fixed-size copy without measuring.
6. Propose a user message when an old execution is gone and how to preserve drafts in the service if the data is valuable.
7. Analyze when an intermediate configuration, such as `3/8`, should be used instead of the two extremes.

### Follow-Up Questions

- Why does adding a `subflow-state` not necessarily create an additional independent execution in the session?
- In an application with multiple `FlowExecutor` beans, which beans must you inspect before concluding a new configuration has taken effect?
- If users report "lost forms" after a rolling deployment, why check replication/classloader/session compatibility before increasing `max-executions`?
- If increasing H makes Back work but GC pauses exceed SLO, would you prioritize shrinking scopes, changing navigation structure, or keeping unlimited snapshots? Provide your reasoning and measurement plan.

## 14. Pre-Production Checklist

| Question | Expected Evidence |
|---|---|
| Do you know the SWF version and repository implementation? | Dependency tree, bean/runtime inspection |
| Have you verified which `FlowExecutor` handles the target flows? | Flow registry, handler mapping, and bean wiring |
| Have you chosen a limit for executions/session? | UX rationale and multi-tab data |
| Have you chosen snapshots/execution? | Measured real history and browser Back needs |
| Have you tested browser Back separately from the `back` event? | Tests with actual returned URLs/keys |
| Have you tested launch N+1 and stale keys? | Expected behavior and recovery policy |
| Have you tested session timeout/logout/failover? | Environment-appropriate scenarios |
| Have you verified business idempotency? | Double-submit tests, no duplicate writes |
| Have you measured session size, heap/GC, and p95/p99? | Before/after baselines |
| Are execution-related errors monitored? | Categorized metrics/logs, no key/PII exposure |
| Is a configuration rollback ready? | Rollback plan and basic regression tests |

## 15. Takeaways and References

To control open flows in Spring Web Flow, first distinguish **executions within an HTTP session** from **history snapshots of each execution**. The `max-executions` setting determines how many executions can be retained concurrently per repository policy; when exceeded, the oldest execution is evicted. The `max-execution-snapshots` setting determines history depth: `0` disables snapshots, `-1` allows unlimited snapshots, and positive numbers cap each execution.

A good threshold protects resources while meeting user expectations for multiple tabs and the Back button. Choose it through **measurement**, test stale keys and browser history, manage session/flow lifecycles, keep models lean, and ensure business write operations are idempotent. This is essential to operating a stable multi-step web application.

### Official Documentation

1. [Spring Web Flow 3.0.x Reference Guide — Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_tuning_flow_execution_persistence) — configuring `max-executions`, `max-execution-snapshots`, 0, and -1.
2. [Spring Web Flow 4.0.x Reference Guide — Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/#_tuning_flow_execution_persistence) — same settings on the 4.x line.
3. [SessionBindingConversationManager API (SWF 3.0.1)](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html) — conversations/session limit, eviction, and default 5.
4. [DefaultFlowExecutionRepository API (SWF 3.0.1)](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html) — snapshots/execution, snapshot factory, and default 30.
5. [FlowExecutionRepository API (SWF 3.0.1)](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html) — saving, restoring, locking, and removing flow executions.
6. [Spring Web Flow 4.0.x Reference — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/#_spring_mvc_integration) — how requests/`FlowHandler` handle executions and expired/unknown execution scenarios.
