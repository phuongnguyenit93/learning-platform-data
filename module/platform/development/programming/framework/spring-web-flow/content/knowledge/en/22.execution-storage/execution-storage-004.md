# Flow Snapshots and When Storage Checkpoints Are Created in Spring Web Flow

## 1. What Problem Do Snapshots Solve?

In **Spring Web Flow (SWF)**, an order checkout journey can pass through `view-state` screens for entering details, reviewing, confirming, calling a service, and finishing. Each HTTP request lives briefly, while the journey may last several minutes. When returning a page to the browser, the framework needs to retain enough state so the next button click resumes the **exact flow execution** instead of restarting from scratch.

Some **flow execution repository** strategies support saving **snapshots**: representations of execution state at a point in time that can be used for restoration. This allows the framework to identify an earlier checkpoint when the browser sends a matching **execution key**, provided that checkpoint still exists and the repository permits restoring it.

Consider a user placing an order:

```text
GET  /shop/checkout
     -> Launch flow checkout, display enterDetails.

POST /shop/checkout?execution=e1s1
     body: _eventId=next&email=an%40example.test
     -> Resume, bind/validate, transition to review.

POST /shop/checkout?execution=e1s2
     body: _eventId=back
     -> Resume and return to enterDetails via the back transition.
```

`e1s1` and `e1s2` are **illustrative placeholder values**, not keys you may hardcode. A repository may use a different format or issue keys differently; a key does not even have to change on every request.

**Key idea:** a snapshot is state **managed by Web Flow/the repository** to continue an execution. It is not a copy of the XML flow source, not equivalent to a database transaction, and not a permanently accessible draft.

## 2. Four Frequently Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Flow definition** | Registered blueprint of states/events/transitions | Flow id `checkout` |
| **Flow execution** | A specific running instance, with active state and scopes | Tab A's checkout journey |
| **Execution snapshot** | An execution state checkpoint saved by the repository under its strategy | Checkpoint paused at `review` |
| **Execution key** | Value used by the repository to look up the execution or snapshot to restore | `execution=e1s2` in the illustrative URL |

One flow definition can spawn many executions. One execution can pass through many states and **may** have many snapshots. An execution key can represent the current execution or reference a snapshot, depending on the repository.

### 2.1. A Snapshot Is Not Flow Definition Version 2

Suppose you edit the XML from `<view-state id="review">` to `<view-state id="confirmOrder">` and deploy a new build. An old snapshot is **not** a standalone copy of the old XML source. Resuming still depends on the definitions/classes/configuration loaded by the running application and its version compatibility policy.

During rolling deployments, an execution created on an older build can fail to restore on a newer build if state IDs, form classes, or serialization change. Therefore, you need a policy for in-flight journeys and must store critical business data in durable persistence.

### 2.2. A Snapshot Is Not a Durable Business Checkpoint

Snapshots help Web Flow restore **navigation state**, whereas a business checkpoint is data written to a database or business system. The two have different lifecycles and consistency guarantees.

If a service already created an order and the browser returns to an earlier snapshot, the order **does not disappear on its own**. Undoing business work requires explicit compensation/rollback logic plus authorization and idempotency checks.

### 2.3. Sessions and Conversations Are Not Snapshots

One HTTP session can hold multiple independent flow executions. Each root execution has its own logical conversation and may invoke subflows. A snapshot, when supported by the repository, saves the state of a **specific execution**; do not assume a single snapshot captures every other flow running in the same session.

## 3. What Can a Snapshot Contain?

Depending on the implementation, a snapshot needs enough information to restore the execution at the moment it was saved, such as:

- Flow ID and control metadata to identify the active state or active flow session/subflow stack.
- Values in execution scopes such as `flowScope`, `viewScope`, and related conversation data.
- The form model being edited, variables computed by actions/evaluations, and state needed for subsequent transitions.
- Internal metadata required by the repository to reconstruct the flow execution.

**Do not assume all objects are deep-copied in the exact same way.** The repository may serialize, copy, or retain internal references/representations. What is actually stored, how object sharing works, and memory overhead depend on the version and repository type.

### 3.1. What Snapshots Usually Do Not Guarantee

Snapshots do not automatically preserve:

1. An open database transaction or JDBC connection state.
2. An HTTP request, response, or Java thread kept alive across minutes.
3. The user's entire session, other tabs, or external resources such as Redis and payment providers.
4. A non-serializable resource restored across another node.
5. Any promise that data survives session timeout, server restart, or snapshot eviction.

A classic design error is placing a raw `InputStream` from a file upload or an `EntityManager` inside `flowScope`. Those resources have their own lifecycle and must not rely on snapshots to stay valid.

### 3.2. Why Larger Forms Make Snapshots More Expensive

A `CheckoutForm` holding an email and an address ID is very different from a form holding a 2,000-item catalog or base64 images. If the repository retains multiple checkpoints containing copies of large data, memory/serialization cost scales with the number of retained checkpoints.

Generally, keep **small DTOs and business IDs** in the execution, while files, large entity graphs, and durable drafts belong in dedicated services. When displaying them again, fetch by ID in the service and check authorization.

## 4. When Snapshots Are Created: Looking at the Execution Lifecycle

This is the core of the lesson: **snapshots do not correspond 1-to-1 with every transition, every XML line, or every HTML render**.

In a snapshot-capable execution repository, the meaningful checkpoint typically occurs when the flow has executed far enough to **pause/wait for the next user interaction**, and the framework saves the state needed for resumption. However, **exact capture points, retained snapshot counts, keys, and whether re-rendering the same state captures again all depend on the repository, redirect policy, and version**.

### 4.1. From Start URL to the First Wait Point

A launch request, such as `GET /checkout`, typically:

1. Selects the flow definition via the flow registry and handler.
2. Initializes the flow execution and runs startup steps.
3. Passes through automatic transitions, if any, until it needs to wait for a user event.
4. Prepares/saves resumable state via the repository according to the active strategy.
5. Renders a view or redirects to a view per configuration while providing a continuation URL.

If a flow begins with a chain of `action-state` nodes before reaching a `view-state`, **do not assume each `action-state` creates its own snapshot**. Those actions can execute within the same processing pass before the execution pauses.

### 4.2. After Receiving an Event at a `view-state`

When the user submits:

1. Web Flow reads the key to restore the matching execution/snapshot.
2. Identifies the event such as `next` or `back`.
3. Binds/validates data if the transition configuration requires it.
4. Runs actions and transitions states.
5. If the execution reaches another wait point, the repository saves state so a later request can resume.

When validation fails, the execution can remain at the `view-state` and re-render errors. **Do not assume a new snapshot was created merely because HTML was re-rendered**; the exact outcome depends on the repository mechanism and redirect/same-state policy.

### 4.3. When the Flow Ends

When the execution reaches an `end-state` and completes, the repository usually releases and stops holding the execution as a resumable journey. There is no design reason to create a **continuation snapshot for continuing forever** after the root flow finishes.

If users need to view the result after completion, send them to a business URL like `/orders/ORD-2048` and query the database through an authorization-checked service.

### 4.4. Timing Reference Table

| Situation | Assume a New Snapshot? | Proper Understanding |
| --- | --- | --- |
| Launch into the first `view-state` | **Not unconditionally**; appropriate repositories save resumable state | Inspect the actual key and retained state |
| Passing through intermediate `action-state` | **No** | Automatic transitions can occur in the same pass |
| Sending `next` to the next view | **May** capture a new checkpoint on pause | Capture and key issuance depend on the repository |
| Validation fails, re-render same view | **Do not assume** | Snapshot policy and redirect-in-same-state govern behavior |
| Browser Refresh of a GET page | **Do not assume** | Refresh does not imply a new business event |
| Browser Back then submitting old URL | **No pre-restore capture** | The old key must still have a valid snapshot to resume |
| Root flow enters a subflow | **Do not assume each subflow call is a snapshot** | The subflow is part of the execution stack; snapshots follow pause points |
| Root flow reaches `end-state` | **Do not expect a resumable snapshot** | The journey finished and may be released by the repository |

## 5. Timeline Diagram: Execution, Pause, and Key

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Flow executor
    participant R as Execution repository
    participant A as Business service

    U->>F: GET /checkout (launch)
    F->>F: Initialize and enter enterDetails
    F->>R: Save state at pause point
    R-->>F: Continuation key A
    F-->>U: enterDetails form + URL A
    U->>F: POST URL A, event next
    F->>R: Restore execution from key A
    F->>F: Bind, validate, transition to review
    F->>R: Save review state if repository applies
    R-->>F: Continuation key B
    F-->>U: review form + current URL
    U->>F: POST current URL, event confirm
    F->>R: Restore execution
    F->>A: Create order (business transaction)
    A-->>F: orderId
    F->>F: Reach end-state
    F->>R: Finalize/release execution
    F-->>U: Redirect to business result URL
```

In this diagram, `key A` and `key B` are logical labels, not a guarantee that the key always changes. "Save state" does not imply the repository always keeps multiple historical snapshots; it might keep only the current state.

**If you must answer "at which exact internal callback is a snapshot created?"**, inspect the repository implementation of your **actual SWF version**. At the flow-design level, rely on the contract of "resuming at valid pause points," without coupling business logic to internal snapshot mechanics.

## 6. XML Example: Pause States vs. Automatic States

Suppose the application has `CheckoutForm`, `checkoutService`, and two views `checkout/details` and `checkout/review`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm"
         class="com.example.checkout.CheckoutForm" />

    <view-state id="enterDetails"
                view="checkout/details"
                model="checkoutForm">
        <binder>
            <binding property="email" required="true" />
            <binding property="addressId" required="true" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="review"
                view="checkout/review"
                model="checkoutForm">
        <transition on="back" to="enterDetails"
                    bind="false" validate="false" />
        <transition on="confirm" to="completed">
            <evaluate
                expression="checkoutService.placeOrder(checkoutForm)"
                result="flowScope.orderId" />
        </transition>
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/checkout/success" />
    <end-state id="cancelled"
               view="externalRedirect:contextRelative:/checkout/cancelled" />
</flow>
```

The application must register the flow ID, executor, handler mapping/adapter, `checkoutService` bean, view resolver, form class, and validation/CSRF configuration. This example focuses on boundaries between `view-state` nodes rather than being a complete runnable project.

### 6.1. Which Points Likely Correspond to Snapshots?

In this journey:

- `enterDetails`: the execution pauses for user input. The repository must save state for the upcoming `next` submission.
- After a valid `next`, `review`: the execution pauses again; the repository can save a new checkpoint to accept `confirm` or `back`.
- `confirm`: invokes the service and reaches `completed`; once the root flow finishes, do not expect a new continuation key to continue the order.
- `cancel`: goes to `cancelled` and ends the journey; do not assume a permanently usable snapshot is created.

Clicking `next` when validation fails may simply re-render `enterDetails`. The next snapshot/key **must be read from the current response/view**, never guessed by incrementing a counter.

### 6.2. The View Must Use the Real Continuation URL

In JSP compatible with Spring MVC/Web Flow:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="email">Email</label>
    <input id="email" name="email" type="email">

    <label for="addressId">Address ID</label>
    <input id="addressId" name="addressId">

    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
</form>
```

`flowExecutionUrl` is provided by Web Flow in compatible view contexts, ensuring the form posts back to the **current execution**. Never hardcode `/checkout?execution=e1s1` because keys vary per run and may change per snapshot.

With JSF or other view integrations, event and URL mechanics may differ from the JSP example. When testing, inspect the **actual requests/responses of your stack**.

## 7. Snapshots, Execution Keys, and Browser URLs

In common Spring MVC/Web Flow setups:

```text
Start URL:
    /checkout

Illustrative continuation URL:
    /checkout?execution=e1s1

Event request:
    POST /checkout?execution=e1s1
    _eventId=next&email=an%40example.test
```

The `execution` parameter identifies the state to restore via the repository; `_eventId` selects the action in the active state. These two values do not substitute for one another.

### 7.1. Why Not Parse `e1s1`?

Some examples or implementations use keys looking like `e1s1`, `e1s2`, hinting at execution/conversation and snapshot identifiers. Still, **the format is an implementation detail**, not a business API:

- Do not invent `e1s3` from `e1s2`.
- Do not take `s2` to infer the user is on step 2.
- Do not use `e1` as `orderId`.
- Do not assume an old key remains valid once a new key is issued.
- Do not save a continuation URL as a bookmark or email link to open days later.

The repository can evict old snapshots, end the execution, or lose the session. Even a syntactically valid key can fail to find state.

### 7.2. The HTTP Session Still Matters

With an HTTP-session-based repository, a key usually has meaning only within the session holding that execution. A user opening two distinct root flows simultaneously can have the **same session cookie yet different keys**.

Copying a continuation URL to another browser without the original session is not guaranteed to resume. If building a custom repository, the application must still enforce strict authentication/authorization; never treat possessing a key as proof of access rights.

## 8. Snapshots vs. Browser Back vs. the `back` Transition

Two seemingly similar actions can produce very different results:

**Flow `back` event:** the current page sends a `back` event to the running execution. Because the flow definition has `<transition on="back" to="enterDetails">`, the framework navigates according to state-machine rules.

**Browser Back button:** the browser reopens a page or URL from history. Submitting from that old page may send a request carrying an old snapshot key. The repository might restore it, report the key is no longer valid, or behave differently depending on redirect configuration.

| Question | `back` Event | Browser Back |
| --- | --- | --- |
| Who determines the target state? | Transition in the flow definition | Browser history and actual URL/snapshot state |
| Requires a declared event? | Yes, to transition within the flow | No event needed to view the cached page; submitting afterward sends an event |
| Needs a valid key? | Yes, to resume the current execution | Yes, if submitting back to the server to resume a snapshot |
| Automatically undoes database writes? | Not automatically | No |
| Recommended for business back navigation? | **Prefer this** | Not a replacement for an official transition |

### 8.1. Redirects and Post/Redirect/Get

Web Flow can issue redirects when an execution pauses at a `view-state`. The **Post/Redirect/Get (PRG)** strategy reduces browser re-POST prompts on Refresh. However, a redirect **does not mean** a new snapshot was created, and PRG **does not guarantee** a service cannot be called twice via retries/double-clicks.

Options controlling redirect-on-pause or redirect-in-same-state must be checked for your project's version/configuration. Changing a redirect policy alters visible URLs and history behavior, so always re-test Back/Refresh after adjusting it.

### 8.2. When Validation Fails

Suppose the user is at `enterDetails` and clicks `next` with a malformed email:

1. The request sends the key and `next` event.
2. Binding/validation detects an error.
3. Web Flow can keep the user at the `view-state`, displaying errors and entered data.
4. The post-error view may render or redirect per configuration.

Do not conclude "a new snapshot was created" merely because the page re-rendered. In tests, grab the latest URL/key from the view and inspect what the repository stored if you need to verify retention.

## 9. Repository Configuration and Snapshot Retention Count

Some Spring Web Flow versions/configurations allow declaring repository limits such as:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10" />
</webflow:flow-executor>
```

This XML is an **illustrative namespace configuration snippet** for stacks supporting these attributes. Verify exact syntax, defaults, and semantics against your Spring Web Flow/repository version.

| Parameter | Purpose | Common Misconception |
| --- | --- | --- |
| `max-executions` | Caps executions held in the corresponding repository/session context | Not every session always holds that many executions |
| `max-execution-snapshots` | Caps snapshots retained per execution in snapshot-capable repositories | Does not mean every event writes a snapshot or that that many always exist |

### 9.1. When Limits Are Reached

Depending on the implementation, the repository can evict old executions or snapshots to stay within limits. An older open tab may hold a continuation URL pointing to an evicted state. When the user switches back and clicks Next, they may see an error stating **the execution/snapshot could not be restored**.

Lowering limits saves memory but impacts Back/Refresh, multi-tab usage, and flow completion window. Raising limits supports deeper history but consumes more RAM or session-store capacity. **Choose values through measurement and realistic testing**, not by counting XML steps.

### 9.2. Measuring Current State vs. History

A repository storing only current state behaves **significantly differently** from one storing multi-snapshot history. Ask before optimizing:

1. Which implementation is in use?
2. Are snapshots created on pause? Which checkpoints are retained?
3. Is state stored in heap, replicated HTTP sessions, or an external store?
4. What is the measured snapshots/execution count under realistic workload?
5. When an old key is evicted, how does the application report errors and recover?

Never treat `max-execution-snapshots="10"` as proof that 10 snapshots always exist.

## 10. Memory, Serialization, and Performance

A rough estimation model when snapshots have independent storage footprints:

```text
M_snapshots ≈ S × E × K × D

S = active HTTP sessions under node load
E = average retained root executions per session
K = average retained snapshots per execution
D = incremental footprint per snapshot (bytes or KiB)
```

Suppose during peak load one node has:

- `S = 1,200` HTTP sessions.
- `E = 1.5` executions/session.
- `K = 8` snapshots/execution.
- `D = 24 KiB` per snapshot from **controlled measurement**.

Then:

```text
M_snapshots ≈ 1,200 × 1.5 × 8 × 24 KiB
            = 345,600 KiB
            = 337.5 MiB
```

This is **not** the entire Web Flow heap or `-Xmx`. You also have execution metadata, session attributes, application caches, temporary buffers during serialize/deserialize, JVM/GC overhead, and concurrent request processing.

If snapshots share object references or are stored compressed/as byte arrays differently, simply multiplying `K × D` may misrepresent retained heap. Measure real object graphs using a profiler/heap dump or check actual session-store payload sizes.

### 10.1. Which Metrics Should You Monitor?

| Metric | Why It Matters |
| --- | --- |
| Active sessions | Baseline for estimating live contexts |
| Stored executions/session | Spots multi-tab/parallel flow usage |
| Retained snapshots/execution | Measures pressure from state history |
| Snapshot/session payload bytes | Shows serialization, network, and external store costs |
| Heap used after GC / old-gen occupancy | Separates long-lived footprint from short-lived allocations |
| p95/p99 resume latency | Detects load/deserialization/contention bottlenecks |
| Resume failures by reason | Surfaces stale keys, session timeouts, snapshot evictions |
| Session store TTL/eviction | Shows state disappearing due to infrastructure rules |

Heap dumps contain user data; restrict access and purge them per security policy. Serialized network payload size does not directly equal retained JVM heap size.

## 11. Snapshots Do Not Undo Business Side Effects

This is the most dangerous design mistake when snapshots are misunderstood. Consider the flow:

```text
enterDetails -> review -> confirm
                        -> checkoutService.placeOrder(...)
                        -> completed
```

Once the service commits an order, the database has a new record. If an old key is restored and the user submits `confirm` again, **restoring the snapshot does not roll back the newly created record**.

The application must protect itself with:

- Business-appropriate database transactions and unique constraints.
- A business-managed **idempotency key** when creating orders/payments.
- Order/workflow status checks before writing.
- Retry/compensation design when interacting with external services.
- Never using HTTP GET to trigger order creation, payment, or deletion events.

### 11.1. Saving Drafts Differs from Saving Snapshots

For registration forms filled out over multiple days, a draft should have a **draft ID** and ownership stored in the database. When the session expires, the user logs back in, starts a **new execution**, and the service loads the draft.

Never promise users "just bookmark the URL with `execution=...` and reopen it next week," because the repository can drop state due to timeout, eviction, deployments, or flow completion.

### 11.2. Old Snapshots Can Carry Stale Data

If at `review` the user updates their address and later goes back to a snapshot captured before that edit, the restored execution reflects **values from that older checkpoint**. Database records, item prices, and changes from other sessions may have moved on.

Before `confirm`, the service must re-validate dynamic data (pricing, inventory, ownership, entity status) instead of trusting a snapshot as an always-accurate business view.

## 12. Testing Snapshot Timing

Test against the **behavioral contract** first, and inspect repository internals only if a test explicitly requires verifying checkpoint counts.

### 12.1. Functional Test Matrix

| Test Case | Action | What to Verify |
| --- | --- | --- |
| Launch | Send GET start URL | New execution reaches initial state with a valid continuation URL |
| Valid Next | POST `next` event with valid form | State moves to review; form data persists |
| Validation fail | POST `next` with bad email | Does not reach review; errors shown; current URL/key still works |
| `back` event | From review send `back` | Returns to enterDetails via flow logic, not browser history |
| Browser Back | Keep old URL then submit from old page | Behavior matches configured snapshot retention policy |
| Multi-step no pause | Pass through automatic action-state chain | Do not assume every action writes a snapshot |
| Subflow | Root invokes subflow containing a view-state | Resumes flow stack properly; scopes/input/output remain intact |
| Snapshot limit | Create more pause points than test limit | Old keys behave per retention policy |
| End-state | Confirm and finish root flow | Service runs cleanly; execution is not assumed resumable forever |
| Retry confirm | Send duplicate request near commit time | Does not create two orders or double-charge |
| Session expiry | Expire session then submit old URL | Controlled error/recovery without leaking data |

### 12.2. Flow Test Pseudocode

```text
startFlow("checkout")
assertCurrentState("enterDetails")

submitEvent("next", {
    email: "an@example.test",
    addressId: "42"
})
assertCurrentState("review")
assertFormModel.email == "an@example.test"

submitEvent("back")
assertCurrentState("enterDetails")

submitEvent("next", validForm)
assertCurrentState("review")

submitEvent("confirm")
assertFlowEnded()
verify(checkoutService).placeOrder(...)   # Using your actual test framework
```

This pseudocode describes test intent, **not runnable API calls**. Implement it with your SWF version's test utilities. In HTTP tests, preserve session cookies across requests and read the actual continuation URL from responses/views.

### 12.3. When Do You Really Need to Count Snapshots?

If a requirement tests `max-execution-snapshots`, do the following:

1. Identify the repository implementation and state storage backend.
2. Configure a small limit in staging/test without touching production data.
3. Perform multiple interactions causing the execution to pause at view-states, saving every URL returned by the framework.
4. Re-submit events using older URLs in the **same session** to observe which still resume and which were evicted.
5. Cross-check with metrics/instrumentation if the repository exposes snapshot inspection APIs.
6. Repeat with validation failures, Back/Refresh, and redirect policies to observe differences.

Never count `next` clicks and declare that to be the snapshot count. When instrumentation is unavailable, behavioral tests and profiling actual stored state are far more reliable than guessing from key formatting.

## 13. Multi-Node Deployments and Restoration Errors

When the HTTP session/repository lives on a single node, a key helps only if the next request reaches the matching state. In multi-node clusters, verify:

- **Sticky sessions:** requests route back to the node holding the session; if a node dies, the execution may be lost.
- **Session replication:** execution/snapshot data must serialize and replicate cleanly; incompatible objects break failover.
- **External session store:** state lives in shared storage, but every resume loads/deserializes and saves back; large snapshots increase latency and bandwidth.
- **Rolling deployments:** changing flow definitions/classes can prevent snapshots from the prior version from restoring.

```mermaid
flowchart LR
    B["Browser: session cookie + execution key"] --> LB["Load balancer"]
    LB --> A["Node A"]
    LB --> C["Node B"]
    A --> RA["Repository/session A"]
    C --> RB["Repository/session B"]
    RA --> K{"Snapshot still found?"}
    RB --> K
    K -->|"Yes"| OK["Resume execution"]
    K -->|"No"| ERR["Handle expiration / cannot restore"]
```

In clustered setups, run integration tests at the real HTTP/infrastructure layer. A flow-level test or MockMvc inside one application context does not verify sticky sessions, replication, or failover.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Check Step |
| --- | --- | --- |
| Next goes back to first step | Form submits to start URL instead of continuation URL | Inspect `flowExecutionUrl` and form `action` |
| Old key fails to resume | Snapshot evicted, execution ended, or session timed out | Check retention/repository/session |
| Browser Back shows old form, submit fails | History holds an expired URL | Use a `back` transition; provide recovery messaging |
| Refresh causes unexpected state | Redirect policy, current snapshot, browser cache | Test PRG and actual URLs |
| Memory grows over long journeys | Repository keeps many snapshots or large scopes | Measure snapshots/execution and retained size |
| Data "reverts to an old version" | Resumed an old snapshot or hit browser cache | Separate Web Flow state from business data |
| Service creates duplicate order | Retry/double-click or old snapshot didn't undo side effects | Add idempotency/business constraints |
| Test asserts key must be `e1s2` and fails | Hardcoded format and snapshot counter | Extract key from response/view; do not increment |
| Fails only after deploy | Old snapshot/class/flow definition incompatible | Review rollout strategy and session migration |
| Fails only on another node | Session affinity/replication/session store issue | Compare node, cookie, repository |
| Valid submit stays on same view | Binding/validation failure | Check event, field errors, and binder |

### 14.1. Separating Key Errors from Event Errors

A request can fail before restoring the flow, or restore successfully and fail to advance:

**Execution/snapshot lookup failure:** wrong session, non-existent key, evicted snapshot, storage backend error.

**Post-resume failure:** event doesn't match `on`, binding/conversion failure, validation blocks transition, or service throws an exception.

Track milestones like `flow ID → execution key (masked if logged) → state → event → validation/transition → service outcome`. Do not log full session cookies, sensitive form fields, or raw snapshots.

## 15. Practice Exercises

### Exercise 1 — Identify Pause Points

Given flow: `start → actionStateA → actionStateB → viewStateDetails → viewStateReview → endState`. The first two action-states transition automatically without waiting for input.

**Question:** Can you conclude the snapshot count equals the number of states traversed?

**Answer:** No. If the repository creates snapshots when an execution pauses, `viewStateDetails` and `viewStateReview` are the meaningful points to examine for resumable state storage. The `action-state` chain does not necessarily create separate snapshots. Actual snapshot count must be measured against your implementation/configuration.

### Exercise 2 — Key in Browser History

A user navigates from `enterDetails` to `review`, keeps the old URL from `enterDetails`, and goes back to submit it after several further steps.

**Question:** When can the old request succeed?

**Answer:** It depends on whether the repository still retains that snapshot, the HTTP session is still valid, and the request submits a valid event. If the snapshot was evicted or the session was lost, display an expiration/cannot-restore notice instead of guessing state from the old URL.

### Exercise 3 — Snapshots and the Database

The service already committed `orderId=ORD-2048`. The user navigates back to an earlier review checkpoint and clicks Confirm again.

**Question:** Does the snapshot automatically roll back the first commit? How should this be handled?

**Answer:** No. The service must enforce idempotency, unique constraints, and order state validation. Never rely on the repository rejecting an old key to protect business data.

### Exercise 4 — Footprint Estimation

There are 600 sessions, averaging 2 executions/session and 5 snapshots/execution. Each snapshot has a measured footprint of 32 KiB, assuming independent storage for estimation.

**Answer:** `600 × 2 × 5 × 32 KiB = 192,000 KiB = 187.5 MiB` for snapshots alone. Add session metadata, execution overhead, application state, and temporary buffers before sizing heap.

### Exercise 5 — Choosing Retention Settings

Users need to go back and edit across the last three steps, while the system currently holds too many snapshots on long flows.

**Hint:** Verify the repository type and measured snapshot counts; test lower retention limits in staging; test the `back` event, browser Back, Refresh, stale tabs, timeouts, and recovery. Do not assume setting `max-execution-snapshots=3` equals exactly three business steps, because one step does not necessarily equal one snapshot.

## 16. Key Takeaways

- **A snapshot is execution state saved by the repository for resumption**, not a versioned flow XML file or a durable business record.
- Meaningful checkpoints typically occur when the execution **pauses to wait for interaction**; do not assume every state, transition, HTTP request, or render creates a snapshot.
- **Execution keys** look up executions/snapshots; they are opaque tokens and must not be hardcoded or inferred from step counts.
- Old snapshots can expire due to **retention limits, session expiry, flow completion, deployments, or repository errors**. Browser Back does not replace a flow `back` event.
- Restoring a snapshot **does not roll back database writes** or service side effects. Protect sensitive operations with transactions, authorization, and idempotency.
- Tuning `max-executions` and `max-execution-snapshots` requires balancing memory, multiple tabs, Back/Refresh, and recovery based on real measurements.
- Tests should grab real continuation URLs at each step, preserve the HTTP session, distinguish snapshot errors from validation/event errors, and offer recovery from persisted business data.
