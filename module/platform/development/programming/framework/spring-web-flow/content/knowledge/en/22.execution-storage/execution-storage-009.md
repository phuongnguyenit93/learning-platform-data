# Impact of Disabling Snapshots on Navigation History

In Spring Web Flow, a flow execution can span multiple HTTP requests. After each processing cycle, the framework needs to store enough state so the next request resumes the right state, scopes, and journey data. Beyond the current state, the repository can retain snapshots of earlier points in time. These snapshots allow restoring an execution to a previously saved checkpoint, supporting back navigation via browser history.

Disabling snapshots changes how the application handles requests that return to an older state. The browser may still display a prior page from its local cache, yet that does not guarantee the server still holds a corresponding snapshot to resume the flow from that page. Therefore, it is important to understand the distinction between browser display history, flow execution snapshot history, and business navigation modeled with transitions.

This lesson belongs to the **Execution Storage** chapter of the **Spring Web Flow** module. The module teaches how to model multi-step web journeys using states, events, transitions, and subflows; practice form binding, validation, scope and session management, Spring MVC integration, testing, and flow recovery on failure.

## 1. What Is a Snapshot in Spring Web Flow?

A flow execution stores the state of a running flow: current state, data in scopes, subflow state, and metadata required to process the next request. When the flow pauses to await user interaction, the execution repository stores that state so it can be restored on a subsequent request.

A **Snapshot** is a point-in-time capture of execution state. The repository can retain multiple snapshots of the same execution. Each snapshot represents a checkpoint the flow reached during interaction.

Consider a booking journey:

1. The user selects a service.
2. The user chooses a date and time.
3. The user enters contact details.
4. The user reviews and confirms.

After each request cycle when the flow pauses for the user, the framework can save a corresponding snapshot. When the user clicks the browser Back button to return to an older execution URL, the repository can use the old snapshot to restore the prior state, provided that snapshot still exists and the repository supports it.

Distinguish three concepts:

| Concept | Content | Managed By? |
|---|---|---|
| Browser history | List of URLs and documents visited by the browser | Browser |
| Snapshot history | Saved flow execution states available for restoration | Flow execution repository |
| Business navigation | Steps modeled using states, events, and transitions | Flow definition and flow engine |

These three histories are related but not identical. The browser may keep an old page cached even after the server-side snapshot has been deleted. Conversely, the application can deliberately move a user back to an earlier step using a transition without restoring a browser-history snapshot.

## 2. How Do Snapshots Support Back Navigation?

In snapshot storage mode, the flow execution URL usually carries information identifying both the execution and the corresponding snapshot checkpoint. When the browser resubmits an old URL, the repository can locate the target snapshot, reconstruct flow state at that point, and process the incoming request.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant W as FlowExecutor
    participant R as ExecutionRepository
    participant S as SnapshotStore

    U->>W: Send request with current execution key
    W->>R: Restore flow execution
    R->>S: Find snapshot pointed to by key
    S-->>R: Snapshot state
    R-->>W: Restored execution
    W->>W: Process event and transition
    W->>R: Save new state / new snapshot
    R-->>U: Return view and new continuation URL
~~~

For example, the user is on the confirmation screen. They click browser Back and resubmit the URL associated with the earlier snapshot. If that snapshot still exists, the flow can be restored to the contact-entry screen.

This restoration capability depends on the repository type, snapshot configuration, and how long snapshots are retained. Never assume every repository setup supports the exact same browser back behavior.

Nor is a snapshot a copy of the HTML page. It stores server-side execution state according to the repository's mechanism. When restoring a snapshot, the view may be re-rendered from saved state; displayed content can still differ if external data changed or the view invokes a service fetching fresh data.

## 3. How Does Disabling Snapshots Affect Behavior?

When snapshots are disabled or the retained snapshot count is configured to zero, the repository no longer keeps older historical state to restore via normal snapshot lookup. The flow still needs to store the current state to continue the next request; disabling snapshot history does **not** mean the flow loses the ability to span multiple requests.

Common effects:

- The latest request can still resume the current execution as long as the current key and state remain valid.
- The browser Back button may show a cached older page, yet submitting a request from that old page may fail to restore a disabled or evicted snapshot.
- Users may encounter an unavailable-execution error, a restoration failure, or be routed to an expiration page depending on app configuration.
- Multiple tabs holding older URLs risk sending requests based on stale state.
- The application lowers the cost of storing multiple execution copies, but must design explicit navigation and error recovery.

Comparing the two options:

| Behavior | Retaining Snapshots | Disabling Snapshot History |
|---|---|---|
| Resume the latest execution | Yes | Yes, while the repository still stores current state |
| Restore execution from an old URL | Possible, while snapshot still exists | Cannot rely on old snapshots |
| Browser Back | Can restore earlier flow state | May only display cached page; submission may fail |
| Multiple tabs | Can return to retained snapshot checkpoints | Requests from old tabs easily become stale requests |
| State storage cost | Higher when retaining many snapshots | Lower by not keeping snapshot history |
| Business navigation via transitions | Still works | Still works |

The critical point is that disabling snapshot history does not automatically clear the browser's URL history and does not replace transitions in the flow definition. It only changes the ability to restore older saved versions of execution state.

## 4. Configuring Snapshot Count

In Spring Web Flow configuration, the snapshot limit is typically controlled via the **`max-execution-snapshots`** attribute on the flow executor or repository config. This value specifies the maximum number of snapshots retained per flow execution. When the limit is exceeded, the oldest snapshots can be evicted to stay within the cap.

Illustrative XML configuration:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry"
                       max-execution-snapshots="10" />
~~~

With this configuration, the repository is instructed to retain at most 10 snapshots per execution under the active Spring Web Flow version's mechanism. When the user advances through more requests, older snapshots may drop out of history.

If you want to disable snapshot history retention, some versions/configurations allow setting this limit to 0:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry"
                       max-execution-snapshots="0" />
~~~

Verify the exact meaning of `0` and attribute placement in your project's Spring Web Flow version before deploying. Never assume every custom repository implementation interprets this value identically to the default repository. If the application supplies its own `FlowExecutionRepository` or snapshot factory, behavior is governed by that implementation.

Reducing the snapshot limit from a large value to a small one also reduces recoverable history depth. Setting a small limit is not identical to disabling snapshots completely: the repository can still retain a few most recent checkpoints while evicting older ones.

## 5. Disabling Snapshots Is Not Disabling Current State Storage

This is a misconception to avoid. A flow execution must still have a mechanism to save and restore current state across requests. Snapshot history is the layer that stores previous state versions to support traveling backward.

If an application accidentally swaps the repository or disables current execution persistence altogether, the next request cannot locate the execution and the flow cannot continue. That is an execution-storage misconfiguration, not simply the effect of disabling snapshot history.

You can distinguish:

- **Current state storage:** required to continue the flow after each request.
- **Historical snapshot storage:** optional per repository and app policy, supporting restoration to prior states.
- **Durable business data storage:** handled by a database or business storage system, supporting recovery after the flow/session ends.

Never use snapshots as business record storage. Snapshots have a lifecycle tied to the execution and repository; they can be capped, evicted, or lost when a session expires. If a user needs to resume an order the next day, persist a draft keyed by a business ID in the database.

## 6. Browser Back Differs from a Back Transition in the Flow

If the product requires users to return to an earlier step reliably, model that action as an explicit transition in the flow definition.

Example:

~~~xml
<view-state id="enterContact" view="booking/contact">
    <transition on="back" to="chooseSlot" />
    <transition on="continue" to="review" />
</view-state>

<view-state id="chooseSlot" view="booking/slot">
    <transition on="continue" to="enterContact" />
</view-state>
~~~

The view can provide a "Back" button that sends the **`back`** event to the running flow execution. The flow engine executes the transition from **`enterContact`** to **`chooseSlot`**. This is explicitly defined business navigation and does not depend on whether the browser can restore an old snapshot.

When transitioning back to a prior state, decide which data should be kept:

- A confirmed service selection may remain in flow scope.
- The selected date and time may be preserved or reinitialized according to business rules.
- Data entered on the contact screen may be preserved for editing, if appropriate.
- Preview data used solely by the old screen can be recomputed.

A transition does not automatically reverse side effects already applied in external systems. If an earlier step reserved inventory, created an order, or charged a payment, transitioning back does not roll back the database or payment gateway. Use transactions, business status states, and compensating operations when needed.

## 7. Snapshots, Multiple Tabs, and Stale Requests

When a user opens the same flow in two tabs, each tab may hold an execution key URL rendered at a different time. If one tab advances the flow, the other tab may still hold an old key or snapshot reference.

When snapshot history is retained, the repository may restore an earlier checkpoint if that snapshot still exists. However, reverting to a snapshot rolls flow state back into the past, so the application must verify whether external business data changed in the meantime.

When snapshots are disabled, a request from an older tab may have no restorable checkpoint. The application should:

1. Detect errors caused by an unavailable execution key or snapshot.
2. Never blindly process the event as if the form data belonged to the latest state.
3. Display a message explaining that the journey has changed or expired.
4. Provide a link to return to the start page or restart the flow.
5. If durable business drafts exist, let the user reload the draft after authentication and authorization checks.

Never replay an old request automatically onto the latest state. That request may carry form payload constructed for an earlier state and cause unintended behavior.

## 8. Impact on Performance and Resources

Each snapshot can contain a substantial portion of execution state, including flow scope, form data, subflow info, and objects kept in scopes by the app. Retaining many snapshots increases memory or storage footprint depending on the repository implementation.

Benefits of reducing or disabling snapshots:

- Fewer execution versions need to be stored.
- Lower cost for snapshot creation, serialization, and restoration.
- Lower risk of retaining multiple copies of large objects in the session or repository.
- Less time spent cleaning up old snapshots.

In return, users have less ability to restore prior state via browser Back. If a flow has many steps and users frequently backtrack, disabling snapshots can hurt UX and increase restarts.

Never treat disabling snapshots as the sole fix for memory issues. First inspect what lives in flow scope and conversation scope. Avoid storing large entities, unbounded collections, uploaded files, or re-queryable objects. Keep only IDs or minimal DTOs where possible, and paginate displayed lists.

## 9. Impact on Security and Sensitive Data

Snapshots can retain data carried by the flow across scopes. If a form holds personal details or sensitive data, keeping many snapshots means multiple copies of that data persist for as long as the execution stays alive.

When designing a snapshot policy:

- Place only essential data in flow scope and conversation scope.
- Never store passwords, long-lived secret tokens, or sensitive payment credentials in flow state.
- Define snapshot and session lifetimes according to security requirements.
- Verify whether the repository stores data in the session, heap, or another backend and apply appropriate protections.
- Ensure users can only restore executions belonging to their valid session and authorization scope.
- Never log execution keys, snapshot payloads, or sensitive data in unprotected logs.

Disabling snapshots reduces duplicate data copies, yet does not replace minimizing stored execution data and enforcing access control.

## 10. Testing When Changing Snapshot Policy

Before disabling snapshots in production, test both normal progress and backward navigation paths.

| Scenario | With Snapshots Retained | With Snapshot History Disabled |
|---|---|---|
| Continue from current view | Execution restores and handles event | Current execution still resumes if repository stores current state |
| Click browser Back | Can restore prior snapshot if still retained | Cached page may appear, yet old request may fail |
| Submit form from old page | Can restore matching snapshot | Must handle stale execution/snapshot error |
| Open two tabs and submit sequentially | Test snapshot policy and concurrent access | Stale tab should be detected and guided to refresh |
| Snapshots exceed limit | Old snapshots evicted per policy | No snapshot history to restore |
| Session expires | Snapshots tied to session/execution are gone | Execution is gone too; requires restart or draft recovery flow |
| Business side effects written to DB | Snapshots do not auto-undo external data | Back transitions also do not auto-undo external data |

A test suite should include:

1. Launch the flow and confirm the initial request creates an execution.
2. Advance through at least two view-states and store distinct values at each step.
3. Inspect the execution URL or key received by the view according to your version's mechanism.
4. With snapshots enabled, replay an earlier snapshot URL and verify restoration behavior.
5. With snapshots disabled, replay an old URL and verify the app handles the error cleanly.
6. Verify the flow's **`back`** transition continues working independently of browser Back.
7. Test session timeouts, multiple tabs, duplicate submissions, and requests from stale tabs.
8. Confirm business actions are not duplicated or wrongly undone when users go back.

Tests must run against the application's real repository and configuration. Mocking a simple flow engine verifies transitions, but cannot prove repository snapshot behavior.

## 11. Choosing the Right Snapshot Policy

Keeping snapshots is usually helpful when:

- The journey has many steps and users expect browser Back to work.
- View-states hold entered data that needs point-in-time restoration.
- The app wants multiple backtrack checkpoints within a clear bound.
- Snapshot storage overhead is acceptable.

Reducing snapshot count fits when:

- The flow is long, yet users only need to back up a few recent steps.
- Execution payloads are relatively large.
- The app needs to balance back-navigation with session resources.
- The product provides explicit business navigation and relies little on browser Back.

Disabling snapshot history may fit when:

- The journey is designed strictly as forward-only.
- The app defines explicit back transitions or controlled restarts.
- Requests from old URLs are handled with clear messaging and recovery paths.
- Reducing storage overhead matters more than restoring older checkpoints.

No single snapshot limit fits every application. Decide based on execution payload size, flow duration, desired navigation UX, concurrent load, and data persistence policy.

## 12. Rollout Process for Snapshot Changes

When modifying snapshot settings, follow this sequence:

1. Identify the repository used by the flow executor and verify how that implementation supports snapshots.
2. Check the current snapshot limit and what the new value means in your active Spring Web Flow version.
3. Measure execution payload size and retained snapshot counts under realistic load.
4. Define expected behavior for browser Back, multiple tabs, and stale execution URLs.
5. Design explicit back transitions or restart paths when snapshots cannot be restored.
6. Ensure data requiring long-term recovery is stored in the business layer.
7. Test against the real repository setup prior to rollout.
8. Monitor execution restoration errors, session timeouts, memory, and user feedback after release.

Disabling snapshots reduces the ability to revert to older execution states, without eliminating current-state storage needed to continue the flow. By distinguishing snapshot history from browser history and business transitions—and designing recovery paths for stale URLs—a Spring Web Flow application can control storage resources while keeping user journeys clear and consistent.
