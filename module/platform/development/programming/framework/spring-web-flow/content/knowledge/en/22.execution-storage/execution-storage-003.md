# Conversations and Active Executions Within a Session

## 1. One HTTP Session Can Contain Multiple Journeys

In **Spring Web Flow (SWF)**, users typically perform a business task across multiple steps: selecting products, entering an address, confirming, and viewing the result. Web Flow models a journey using **states**, **events**, **transitions**, and **subflows**. To resume after each request, the framework needs to store the journey's state somewhere retrievable.

Suppose a customer logs into a store and opens two tabs:

- **Tab A:** starts a `checkout` flow, currently at the enter-address step.
- **Tab B:** starts another `checkout` flow, currently at the review-cart step.
- Inside Tab A, the user also launches a **subflow** to select a shipping address before returning to the confirmation step.

Both tabs may use the **same HTTP session**, yet that does not mean they share the **same flow execution** or **conversation**. Conversely, the subflow in Tab A participates in the same parent journey and can share data in that journey's `conversationScope`.

This is why you must distinguish **HTTP session → conversation → flow execution/root flow and subflow → snapshot**. Confusing these scopes easily causes data loss across steps, interference between tabs, errors when sessions expire, and excessive state retained in memory.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **HTTP session** | Server context tied to a browser/client session via HTTP session mechanism | A logged-in session with a session cookie |
| **Conversation** | Logical multi-request journey context managed by Web Flow's conversation/repository mechanism | One order checkout run from start to finish |
| **Root flow execution** | A run started from a root flow, carrying active state and data needed to resume | The `checkout` execution in Tab A |
| **Flow session / subflow** | Execution of a flow in the root call stack; subflows can be invoked within a root execution | The `selectAddress` subflow invoked by checkout |
| **Snapshot** | Execution state checkpoint saved according to repository capability/policy | Snapshot taken when pausing at the review page |
| **Execution key** | Value used by Web Flow to look up the execution/snapshot to resume | `e1s1` (merely illustrating one key format) |
| **Business ID** | Business data identifier independent of Web Flow | `ORDER-4028` in the database |

### 2.1. An HTTP Session Is Not a Conversation

An HTTP session is typically managed by the servlet container or session infrastructure. It can outlive the end of a flow. One session can hold multiple conversations/flow executions managed by the repository; it can also hold zero executions.

A **Conversation** is the logical boundary of a journey managed by Web Flow. In common implementations, it is tied to one root flow execution, even when that journey calls multiple subflows. **Do not assume one HTTP session equals one conversation**.

### 2.2. A Conversation Is Not a Single Request Processing Run

An execution can be **paused at a view-state**, waiting for the user to click Next. Even though no Java thread is processing a request at that moment, the execution is still **active in the sense that it has not ended** and is stored for resumption.

Therefore, "active execution" in this lesson means an execution that **still exists and is managed by the repository so it can continue**. It is not synonymous with an in-flight HTTP request, a busy thread, or a user currently looking at the page.

### 2.3. A Subflow Is Not Necessarily an Independent Execution in the Session

When a root flow calls a subflow via `<subflow-state>`, Web Flow pushes the subflow onto the running journey and waits for the subflow's end outcome. Different flow sessions within a root execution have their own lifecycles/scopes, while the conversation spans the root flow and all subflows belonging to that journey.

Do not mechanically add each subflow to the "independent executions per HTTP session" count when sizing repository limits. Some internal metrics count flow sessions, while others count root executions/conversations; know the **unit** of the metric you are reading.

## 3. Relationship Between Sessions, Conversations, and Running Flows

The diagram below illustrates **one session with two independent journeys**:

```mermaid
flowchart TD
    H["HTTP session S"] --> C1["Conversation A: checkout"]
    H --> C2["Conversation B: profile update"]
    C1 --> F1["Root execution: checkout"]
    F1 --> F1A["Root flow session"]
    F1 --> F1B["Subflow session: selectAddress"]
    C2 --> F2["Root execution: profile"]
    F2 --> F2A["Root flow session"]
    C1 --> CS1["conversationScope A"]
    C2 --> CS2["conversationScope B"]
```

**Conversations A and B are isolated in their conversation scope data** even though both belong to session S. By contrast, the root flow and subflow inside A can both read data in conversation scope A.

In a repository configured to retain multiple executions, a user can simultaneously have:

```text
HTTP session S
├── Conversation A / execution checkout #1
│   ├── flowScope of root checkout
│   ├── conversationScope A
│   └── subflow selectAddress (invoked inside journey A)
├── Conversation B / execution checkout #2
│   ├── flowScope of another root checkout
│   └── conversationScope B
└── Conversation C / execution editProfile
    └── conversationScope C
```

Even though A and B both use the `checkout` flow definition, they must not share one form object just because the variable is named `checkoutForm` in both. This is an essential property for building multi-tab applications.

## 4. When Is a Conversation Created, Used, and Ended?

A typical multi-step journey goes through these milestones:

1. **Launch:** a request hits the start URL. The flow executor initializes a root execution; the conversation/repository mechanism prepares a storage context.
2. **Pause:** the execution reaches a `view-state`, and state that must be retained is saved per repository policy. The view receives a continuation URL/key.
3. **Resume:** the next request sends the key and an event. The repository locates the saved execution and Web Flow processes the transition.
4. **Call subflow:** the root execution enters a child flow. The journey's `conversationScope` remains the shared context.
5. **Return:** the subflow returns an outcome through an end-state; the root flow receives the outcome and continues.
6. **End:** the root flow finishes, and the repository can release the corresponding execution/conversation; the HTTP session may remain alive.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Flow executor
    participant R as Repository
    participant SF as Subflow

    B->>E: GET /checkout (launch)
    E->>R: Create/save root execution in conversation
    E-->>B: View + continuation URL
    B->>E: POST key + event=editAddress
    E->>R: Restore execution
    E->>SF: Enter selectAddress
    SF-->>E: End-state done + addressId
    E->>R: Save next root state
    E-->>B: Review view + continuation URL
    B->>E: POST key + event=confirm
    E->>R: Restore and handle completion
    E->>R: End/release root execution
    E-->>B: Redirect result
```

This is a **conceptual flow**. Snapshot write frequency, redirect timing, and how the repository manages conversations depend on the specific version/configuration; do not assume every request creates a new snapshot.

### 4.1. The Flow Ended, Yet the HTTP Session Remains Alive

The user confirms successfully and the flow reaches an `end-state`. This is **not equivalent** to calling `HttpSession.invalidate()`. The session can continue serving other requests or parallel flows.

Therefore, when implementing `cancel` or `finish` buttons, distinguish:

- **Ending the flow**: closing this journey in Web Flow logic.
- **Logging out / ending session**: terminating the login/HTTP session context in security infrastructure.
- **Cancelling persisted business records**: an action in the service/database layer, which does not happen automatically just because a flow ends.

### 4.2. Ending a Root Flow Differs from Ending a Subflow

A subflow can reach `<end-state id="done">` and return an outcome event to its parent flow. The parent flow continues from the corresponding `<subflow-state>`. **A subflow ending does not automatically end the root conversation**.

Conversely, once the root execution truly finishes, do not expect the old journey's `conversationScope` to serve as persistent storage for a brand-new flow.

## 5. Which Scopes Belong to Request, Flow, and Conversation?

| Scope | Lifecycle from Web Flow's Perspective | Appropriate Use |
| --- | --- | --- |
| `requestScope` | Data bound to a single request/event processing cycle | Temporary results not needed on subsequent steps |
| `flashScope` | Short-lived data for the next interaction/render | Status messages after a transition |
| `viewScope` | Data for the current view-state | Temporary values used only on one screen |
| `flowScope` | Data bound to the current flow session; subflows have separate flow scopes | Forms or variables serving one flow's states |
| `conversationScope` | Shared conversation data accessible by the root flow and subflows in the same journey | Coordination context shared across the flow call tree |
| HTTP session attributes | Data maintained by the application/session container in the HTTP session | Cross-request/cross-flow info under an explicit design |

**Key point:** `conversationScope` is not synonymous with all HTTP session attributes. It is a Web Flow-managed scope and is isolated across separate root conversations.

### 5.1. Example of Holding Data in `conversationScope`

In a root flow, you can configure:

```xml
<on-start>
    <set name="conversationScope.checkoutChannel"
         value="'WEB'" />
    <set name="flowScope.customerId"
         value="requestParameters.customerId" />
</on-start>
```

`conversationScope.checkoutChannel` can be read from a subflow inside the same conversation. `flowScope.customerId` belongs to the current flow; if a subflow needs `customerId`, pass it explicitly as an input.

This is a syntax example, not complete input handling. A `customerId` received from HTTP must be type-converted/validated and authorization-checked in the service layer so users cannot supply arbitrary IDs to access someone else's data.

### 5.2. Why Not Put Everything in `conversationScope`?

Longer-lived scopes **keep objects in memory longer**, which can bloat snapshots. Placing an entire product catalog, uploaded files, or a huge entity graph in `conversationScope` just so one subflow can read it increases storage/restoration overhead.

Prefer keeping in scope:

- Strongly typed business IDs;
- Small DTOs containing only needed properties;
- User selections and short-lived workflow state;
- Information that cannot be cheaply reconstructed yet is truly required by the next step.

Large payloads or data that must outlive session expiration belong in a database/object store, keeping only the **ID** in the flow after weighing re-query cost and business consistency.

## 6. End-to-End Example: Root Flow and Subflow Sharing a Conversation

Suppose a user is checking out and needs to choose an address. The root flow `checkout` invokes the `selectAddress` subflow to return an `addressId`. This pattern illustrates two ways to pass data: **explicit input/output** for business values and **`conversationScope`** for shared context.

### 6.1. Root Flow `checkout-flow.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Simple initialization example; real applications must validate the ID. -->
    <on-start>
        <set name="flowScope.customerId"
             value="requestParameters.customerId" />
        <set name="conversationScope.checkoutChannel"
             value="'WEB'" />
    </on-start>

    <view-state id="review" view="checkout/review">
        <transition on="editAddress" to="editAddress" />
        <transition on="confirm" to="completed">
            <evaluate
                expression="checkoutService.placeOrder(flowScope.customerId, flowScope.addressId)"
                result="flowScope.orderId" />
        </transition>
    </view-state>

    <subflow-state id="editAddress" subflow="selectAddress">
        <input name="customerId" value="flowScope.customerId" />

        <transition on="done" to="review">
            <set name="flowScope.addressId"
                 value="currentEvent.attributes.addressId" />
        </transition>
        <transition on="cancel" to="review" />
    </subflow-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/checkout/success" />
</flow>
```

Key details to note:

- `flowScope.customerId` belongs to the root flow and is **passed via `<input>`** to the subflow.
- `conversationScope.checkoutChannel` belongs to the conversation and can be shared across this flow tree.
- When the subflow ends with outcome `done`, `currentEvent.attributes.addressId` lets the root flow receive the output value emitted by the subflow.
- The root flow returns to `review` after the subflow finishes. The checkout conversation remains active.

### 6.2. Subflow `select-address-flow.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="customerId" />

    <var name="addressForm"
         class="com.example.checkout.AddressForm" />

    <view-state id="enterAddress"
                view="checkout/address"
                model="addressForm">
        <transition on="save" to="done">
            <evaluate
                expression="addressService.save(flowScope.customerId, addressForm)"
                result="flowScope.addressId" />
        </transition>
        <transition on="cancel" to="cancel"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="done">
        <output name="addressId" value="flowScope.addressId" />
    </end-state>
    <end-state id="cancel" />
</flow>
```

The example assumes `checkoutService` and `addressService` beans, the `AddressForm` class, both flow IDs, and the views are registered. To run, the application also needs Spring MVC/Web Flow infrastructure, binding/validation, CSRF, and proper error handling.

An **input/output contract** keeps the subflow boundary clear: the child flow accepts `customerId`, handles the form, and returns `addressId`. Even with `conversationScope` available, do not assume the parent's entire `flowScope` becomes variables in the child flow. Explicit input/output makes subflows easier to test and reuse.

### 6.3. What Happens If Checkout Is Opened in Another Tab?

If Tab B opens a separate **start URL** and the repository allows creating a new execution, Tab B gets a new conversation. It may have `checkoutChannel = 'WEB'` just like Tab A, yet that data still lives in a **different `conversationScope`**.

If the user simply **duplicates a tab already pointing to a continuation URL/key**, both tabs may reference the **same execution/snapshot**. In that case, they are not independent and can interfere with each other when submitting events. This is a repository/HTTP-layer concern to test, not something solved by renaming scope variables.

## 7. Coexisting Executions in One HTTP Session

An application can support multiple concurrent journeys in a single session. For example, a user:

1. Opens a `checkout` flow in tab A.
2. Opens an `editProfile` flow from a start URL in tab B.
3. Returns to tab A and finishes checkout.
4. Continues editing their profile in tab B.

When the repository is configured to hold these executions concurrently, finishing checkout **does not imply** that the HTTP session or the `editProfile` execution must end.

### 7.1. Why Is an Execution Key Necessary?

When one HTTP session holds multiple executions, the session cookie **only identifies the session**, which is not enough to pick a specific execution. The continuation URL typically includes a Web Flow-issued `execution` parameter so the repository can tell them apart:

```text
Tab A: /checkout?execution=KEY_A
Tab B: /editProfile?execution=KEY_B
```

Keys must be treated as **opaque**: do not parse their structure, increment them manually, or use them as business IDs. Form URLs/actions should come from Web Flow, such as `flowExecutionUrl` in compatible JSP views.

```jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_confirm" value="confirm">
        Confirm
    </button>
</form>
```

Here the key selects the execution; `_eventId_confirm` fires the `confirm` event. The event is valid only if that execution's active state defines a matching transition. Never hardcode `execution=...` in HTML.

### 7.2. Can an Execution Stay "Active" After the User Leaves the Page?

Yes. When a user closes a tab without triggering a completion/cancel action, the repository does not immediately know the browser closed. The execution may remain stored until evicted by limits, timed out, or cleaned up per policy.

Consequently, the number of executions retained in a session can **exceed the number of currently open browser tabs**. Keep this in mind when estimating memory: do not infer active execution counts solely from requests/second or visible tabs.

### 7.3. Distinguishing the `cancel` Event from Session Expiration

A `cancel` event declared in the flow can route to an end-state, closing the journey cleanly in flow logic. When a session expires, the framework may no longer have the state needed to run a cancel transition or cleanup service inside the flow.

If you need to reclaim drafts/reservations in a database, design a business mechanism with TTL/cleanup jobs or suitable transactions; do not rely entirely on the browser sending a `cancel` event.

## 8. Execution Limits and Snapshot Limits

In XML namespace configurations on supported SWF versions, the execution repository can take limit parameters such as:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10" />
</webflow:flow-executor>
```

This snippet illustrates **two categories of limits**. Exact attribute names, defaults, eviction policies, and applicable repository types must be verified against your project's Web Flow version.

- `max-executions`: limits how many executions the storage mechanism retains per repository/session context.
- `max-execution-snapshots`: limits how many snapshots are kept per execution on repositories that support snapshot history.

**Both are upper bounds, not actual counts.** Setting a limit of 5 does not mean every session holds 5 executions; setting a limit of 10 does not mean every execution keeps 10 snapshots.

### 8.1. Tuning Trade-Offs

| Adjustment | What It Can Improve | What It Can Introduce |
| --- | --- | --- |
| Lower retained execution count | Reduces session footprint when users open many flows | Older tabs can no longer resume |
| Lower snapshot history | Reduces memory used for past checkpoints | Browser Back/Refresh with old keys may error |
| Lower session timeout | Reclaims abandoned state sooner | Users filling long forms hit timeouts more easily |
| Shrink scope object graphs | Shrinks footprint per execution/snapshot | Must design data re-loading via services |
| Move session state to external store | Reduces long-lived heap usage on app nodes | Adds serialization, network latency, and new failure modes |

In multi-step flows, **going back to edit and recovering from errors** are UX requirements to test alongside memory usage. Do not slash snapshots purely to hit a RAM target while ignoring users on older tabs.

### 8.2. Estimating Retained State Count

A rough model to guide measurement:

```text
StoredExecutions ≈ ActiveSessions × ExecutionsPerSession
StoredSnapshots  ≈ StoredExecutions × SnapshotsPerExecution
```

Suppose 800 HTTP sessions are alive, each session retains an average of 1.5 executions, and each execution retains 6 snapshots:

```text
StoredExecutions ≈ 800 × 1.5 = 1,200
StoredSnapshots  ≈ 1,200 × 6 = 7,200
```

If each snapshot adds an incremental 18 KiB footprint as **measured in the actual repository**, snapshots alone may use roughly `7,200 × 18 KiB ≈ 126.6 MiB`. That excludes execution metadata, session overhead, shared objects, caches, temporary serialization buffers, JVM, and GC overhead.

These numbers are for illustration; do not apply them blindly to a repository that keeps only current state or shares data across snapshots. Avoid double-counting shared object graphs when estimating retained heap.

## 9. Conversations and Sessions Across Multiple Nodes

In multi-JVM deployments, a request carrying an execution key can resume only when the receiving node **can access the repository/session holding the matching state**.

```mermaid
flowchart LR
    U["Browser + session cookie + execution key"] --> LB["Load balancer"]
    LB --> A["Node A"]
    LB --> B["Node B"]
    A --> RA["Execution repository / session A"]
    B --> RB["Execution repository / session B"]
    RA --> OK{"Key found?"}
    RB --> OK
    OK -->|Yes| RES["Resume execution"]
    OK -->|No| ERR["Session expired / cannot restore message"]
```

Common deployment approaches:

- **Sticky sessions:** try to route subsequent requests back to the node holding the session. Test failover behavior when a node goes down.
- **Session replication:** synchronize required data to peer nodes; object graphs stored in the flow must support serialization/replication and proper synchronization.
- **External session store:** store state in a place accessible to all nodes, such as a properly configured session store. Monitor TTL, payload size, latency, network errors, and concurrent updates.

**The execution key does not contain the full state.** With many repositories, the key is only a lookup reference for stored data. Even a valid key cannot resume if the session expired, the snapshot was evicted, or the node cannot reach the corresponding repository.

### 9.1. Re-Deploying the Application

Retained executions can reference classes, serialized data, or flow definitions from the previous version. After deploying a new release, restoration can fail if structures are incompatible.

For long workflows, persist drafts and confirmed business data to durable storage at appropriate milestones. After a deployment or session timeout, users can launch a new flow and reload a verified **draft ID**. Never depend on old conversations living forever.

## 10. Risks When Multiple Requests Hit the Same Execution

Two requests with the same key can arrive nearly simultaneously if:

- A user clicks `confirm` twice.
- The browser retries on a slow network.
- Two tabs were duplicated from the same continuation URL.
- A script replays a previously captured request.

The repository may apply its own locking/coordination, yet the application should never assume every request executes in isolation or automatically prevents duplicate writes. For business operations, services must enforce **idempotency, consistency, and authorization checks**.

For example:

```text
POST /checkout?execution=KEY_A  + event=confirm
POST /checkout?execution=KEY_A  + event=confirm
```

Even when only one request is allowed to advance the execution, the business layer still needs to know whether the order has already been created in the database. Strategies include unique constraints, one-way state transitions, explicit idempotency keys, and proper transactions.

### 10.1. Securing Conversations and Scopes

- Do not put raw passwords, sensitive payment details, or large uploaded files into `conversationScope` unless genuinely necessary.
- Do not treat `execution` in the URL as authorization. Services must verify the current user's permission on `orderId`, `customerId`, and business entities.
- Validate request input before placing it into scope; scoped data does not become trustworthy merely by surviving across steps.
- Protect state-changing POSTs with CSRF tokens according to your security setup.
- Avoid logging raw keys, session cookies, or entire scopes; use a dedicated correlation/trace ID.
- Do not abuse `conversationScope` as a shared cache across multiple users or multiple root flows; it serves only its corresponding journey context.

## 11. Diagnosing Conversation and Execution Issues

| Symptom | Likely Cause | Priority Check |
| --- | --- | --- |
| Two new tabs running the same flow mix data | Form stored in shared session or mis-scoped/static variable | Verify each tab has its own execution key; check data scope |
| Subflow cannot see parent flow variable | Confused parent `flowScope` with subflow scope | Declare `<input>`/`<output>`; verify shared conversation |
| New flow cannot read old flow's `conversationScope` | Two separate root conversations or old flow ended | Use explicit inputs/business IDs or durable data store |
| Old tab reports execution not found | Execution limit, snapshot eviction, timeout | Check repository/retention settings and session |
| Pressing Back makes old values reappear | Old snapshot restored or form rendered from history | Check actual key/snapshot and Back behavior |
| Flow ends but session remains alive | HTTP session has a different lifecycle from root flow | Verify whether logout is needed or only end-state |
| Memory grows even though users close tabs | Executions have not ended and have not been cleaned up | Measure executions/session, execution age, timeouts |
| Fails only when requests switch nodes | Sticky session or session store/replication failure | Compare node, cookie, repository, and TTL |
| Order created twice on retry | Service lacks idempotency; concurrent requests occurred | Check transactions, unique constraints, and event logs |

When investigating, capture **which session (via a safe identifier), which conversation/root execution, which active state, which event, and whether the key/snapshot still exists**. You do not need to dump full form payloads or tokens into logs to trace the path.

### 11.1. What Does "Active" Mean in Monitoring Metrics?

A dashboard showing `active executions = 500` may be counting **executions that have not ended and remain retained in the repository**, including executions sitting idle at a view-state. A dashboard showing `active requests = 15` counts requests currently executing right now.

The two metrics do not contradict each other. When building alerts, clearly define the **unit** and **measurement point**; include snapshot/execution counts and execution age to spot abandoned journeys.

## 12. Testing Conversations and Multiple Executions

A useful test suite describes scenarios behaviorally instead of depending on a literal `execution=e1s1` format:

| Test Case | How to Run | Expected Outcome |
| --- | --- | --- |
| Two independent flows | Open start URL twice in the same HTTP session | Two independent executions if repository allows; no form mixing |
| Two duplicated tabs | Duplicate a tab currently on a continuation URL | Observe contention behavior; do not assume separate executions |
| Root calls subflow | Fire `editAddress` from checkout | Subflow enters expected state and sees declared conversation context |
| Input/output passing | Root passes `customerId`, subflow returns `addressId` | Root receives output; does not depend on parent flowScope in subflow |
| Subflow cancel | Fire `cancel` event inside subflow | Returns to root via transition without ending root execution |
| Root completion | Send valid `confirm` to end-state | Only that root journey ends; session/other flows remain per config |
| Evicted execution | Exceed limits or expire session in test environment | Old continuation URL cannot access wrong data |
| Old snapshot | Save old URL, advance multiple steps, then re-submit | Follows retention policy; clear message/recovery |
| Concurrency | Send two `confirm` events nearly simultaneously | Does not create duplicate business transactions |
| Multi-node | Launch on one node, resume after routing/failover | Repository/session strategy supports it or fails cleanly |

### 12.1. Concrete Test Walkthrough

1. Within a single test session, open the checkout **start URL** in tab A and tab B.
2. In tab A pick `ADDRESS-A`; in tab B pick `ADDRESS-B`.
3. Verify each tab preserves its own data across a `next`/`back` round trip.
4. In tab A, fire `editAddress` to enter the subflow. Read `conversationScope.checkoutChannel` and verify it holds the value from root A.
5. Subflow A fires `done` with `addressId`; root A returns to `review` showing address A. Tab B remains untouched.
6. Finish checkout in tab A; tab B should still continue if the repository and session remain valid.
7. Re-run with lower repository limits in staging to verify stale-key errors, expiration notices, and recovery paths.

For unit/integration testing of flow logic, use Spring Web Flow's execution test utilities with mock services. To verify **cookies, continuation URLs, multiple tabs, and load balancers**, add tests at the HTTP/browser layer against a real session store. The two levels complement each other.

## 13. Self-Practice Exercises

### Exercise 1 — Count the Units

An HTTP session has two tabs opened from two visits to the `/checkout` start URL. Tab A is currently inside the `selectAddress` subflow, while tab B is at the `review` state.

**Question:** How many HTTP sessions exist, how many root executions exist, and is the subflow necessarily a third root execution?

**Suggested Answer:** One HTTP session, two independent root executions/conversations if allowed by the repository; tab A's subflow runs within root journey A and is not automatically counted as a third root execution.

### Exercise 2 — Choose the Scope

A registration flow calls an OTP subflow. Both the root and subflow need to read a `registrationChannel` value, yet an independent registration flow in another tab must not share that value. Which scope should you choose?

**Hint:** `conversationScope` fits shared context between a root flow and its subflows within the same conversation. For specific business values, explicit input/output still keeps the design easier to test and avoids hidden coupling.

### Exercise 3 — Find the Cause of Missing Data

The root flow stores `flowScope.customerId` and then calls `selectAddress`. The subflow references `flowScope.customerId` and gets `null`.

**Hint:** Each flow session has its own flow scope. The root flow should pass `customerId` via `<input>`, and the child flow should declare `<input name="customerId" />` and read the input variable in the appropriate scope.

### Exercise 4 — Old Tab Cannot Resume

A user opens eight different flows in the same session, while the repository is configured with a limit of five executions. An older tab submits a `next` event and gets an execution-not-found error.

**Hint:** Review the eviction strategy when limits are exceeded, session state, and key handling; offer a start URL or verified draft recovery mechanism. Only increase the limit after measuring footprint and testing multi-tab usage.

### Exercise 5 — Active Duration

A user closes a tab without clicking `cancel`. The execution still shows up as active on the dashboard 20 minutes later.

**Hint:** Active execution usually means **not yet ended and still retained by the repository**, not that the browser is still connected or the server is executing a request. Check session TTL, repository cleanup, and execution age before concluding there is a memory leak.

## 14. Key Takeaways

- **One HTTP session can hold multiple conversations/root flow executions**; each independent journey must be identified by Web Flow's execution key.
- A **Conversation** is the logical context of a multi-request journey; the root flow and its subflows in the same journey can share `conversationScope`, while each flow session has its own `flowScope`.
- **Subflow completion differs from root flow completion**. A subflow end-state can return an outcome so the root flow continues; ending the root flow does not destroy the HTTP session.
- **An active execution** may be paused at a view-state. It still consumes resources while retained by the repository even when no request is running.
- Execution limits, snapshot limits, and session timeouts govern capacity while also affecting Back/Refresh, multi-tab behavior, and recovery.
- Prefer **explicit input/output**, lifecycle-matched scopes, compact data, and services with authorization/idempotency checks. Data that must outlive a conversation belongs in a durable business store.
