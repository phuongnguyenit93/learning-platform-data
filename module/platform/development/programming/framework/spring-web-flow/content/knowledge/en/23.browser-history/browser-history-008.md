# Snapshots evicted due to exceeding history limits

Spring Web Flow stores snapshots of a flow execution so it can restore state when a user navigates back to an old execution URL in browser history. However, the repository does not necessarily keep every snapshot from when the flow started until it finishes. When the number of snapshots exceeds the configured limit, older snapshots can be evicted. The browser still holds that history URL, yet the server no longer has the corresponding state to restore.

In the **Browser History** chapter, this lesson explains why that situation occurs, how to configure snapshot limits, how to distinguish an evicted-snapshot error from an expired flow execution, and how to design a recovery path. This is part of building multi-step journeys with Spring Web Flow: states and transitions must support going back, while the flow must keep appropriately sized data and handle missing historical states safely.

## Learning outcomes

After this lesson, you will be able to:

- Explain the role of snapshots in restoring a flow execution during Back/Forward navigation.
- Distinguish the per-execution snapshot limit from the HTTP session execution limit.
- Configure `max-execution-snapshots` and choose values suited to the workflow.
- Recognize an old execution URL pointing to an evicted snapshot.
- Handle restoration errors with a clear recovery path.
- Avoid storing large payloads or live resources in flow scope.
- Test behavior when history exceeds limits, sessions expire, or executions are evicted.

## 1. How do snapshots help restore history?

A flow execution is a specific run of a flow definition. While running, users move through states, emit events, and produce different versions of state. Spring Web Flow can save execution snapshots so a subsequent request references the exact state version created earlier.

The execution URL typically contains an execution key. Illustrative example:

~~~text
/checkout?execution=e1s4
~~~

In this common key format, `e1` identifies the flow execution and `s4` identifies the snapshot of that execution. As the user moves from one screen to the next, the flow processes events and produces state that can be saved as a new snapshot. The new URL points to this new snapshot.

If the browser navigates back to an old URL, Spring Web Flow uses the execution key to look up the matching execution and snapshot in the repository. If the snapshot still exists, that state can be restored. If the snapshot was evicted, the URL still exists in browser history, yet the repository cannot reconstruct the state from the URL alone.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant W as Spring Web Flow
    participant R as FlowExecutionRepository

    U->>B: Open /checkout
    B->>W: Launch flow
    W->>R: Save snapshot s1
    R-->>W: execution e1, snapshot s1
    W-->>B: URL execution=e1s1

    U->>B: Send continue event
    B->>W: Request execution=e1s1
    W->>R: Restore s1 and process event
    W->>R: Save snapshot s2
    W-->>B: URL execution=e1s2

    Note over R: When limit exceeded, old snapshots are evicted

    U->>B: Click Back to URL e1s1
    B->>W: Request execution=e1s1
    W->>R: Look up snapshot s1
    R-->>W: Snapshot no longer exists
    W-->>B: Execution restoration error
~~~

Point to remember: browser history stores URLs the browser visited; Spring Web Flow's repository stores execution states referenced by those URLs. Both have separate lifecycles. Retaining a URL in browser history does not guarantee the server-side snapshot still exists.

## 2. Why are old snapshots evicted?

Repositories typically cap the number of snapshots kept per flow execution. This limit helps control the size of the session or execution storage. If a flow has many steps, users advance through many states and create many snapshots, forcing the repository to evict older snapshots once the configured cap is exceeded.

For example, an execution retaining at most three snapshots:

| Step | New snapshot | Retained snapshots |
|---|---|---|
| Flow starts | `s1` | `s1` |
| User continues | `s2` | `s1, s2` |
| User continues | `s3` | `s1, s2, s3` |
| User continues | `s4` | `s2, s3, s4` |
| User continues | `s5` | `s3, s4, s5` |

When `s4` is created, the oldest snapshot `s1` is evicted so the repository keeps exactly three snapshots. If the user clicks Back to `execution=e1s1`, the repository no longer has snapshot `s1` to restore.

This is intentional resource management. A low limit reduces the amount of state that must be stored, while also shortening how many historical steps users can backtrack through. A higher limit allows deeper backtracking, at the cost of each execution potentially consuming more storage.

## 3. Configuring max-execution-snapshots

With Spring Web Flow XML configuration, the snapshot limit is placed on the `flow-execution-repository` element inside `flow-executor`:

~~~xml
<flow:flow-executor id="flowExecutor"
                    flow-registry="flowRegistry">
    <flow:flow-execution-repository
            max-executions="5"
            max-execution-snapshots="40"/>
</flow:flow-executor>
~~~

In the example:

- `max-execution-snapshots="40"` limits how many snapshots are kept per flow execution.
- `max-executions="5"` limits how many flow executions are kept in the session per repository configuration.

The two attributes control two different levels. `max-execution-snapshots` bounds history depth within a single execution. `max-executions` bounds how many executions a session can retain, such as when a user opens multiple independent workflows in the same login session.

If users need to step back further, raise `max-execution-snapshots` after estimating state size. Do not set a huge number merely to avoid Back errors. Each snapshot can hold flow state, scoped data, and metadata needed to restore the execution. The larger the flow scope, the higher the storage cost of each snapshot.

Values in the example are illustrative configuration only, not appropriate levels for every application. Choose limits based on how many steps users genuinely need to go back, flow data size, concurrent executions, and the active repository storage mechanism. If the application uses a custom repository, check the corresponding properties of that implementation; the XML example applies to flow execution repositories configured through the Spring Web Flow namespace.

## 4. Distinguishing limit types and causes of lost history

Not every unrestorable execution URL is caused by exceeding the snapshot limit. Distinguish the following cases:

| Scenario | What was lost or limited | Common symptom |
|---|---|---|
| Exceeded `max-execution-snapshots` | Old snapshot within an execution | Old URL still points to execution, yet snapshot key is no longer retained by repository. |
| Exceeded `max-executions` | An older execution in the session | User returns to a URL belonging to an execution already evicted from repository. |
| HTTP session expired | Repository tied to session and executions inside it | Old URLs can no longer locate matching executions. |
| Application restarted with in-memory session repository | Session/execution state not recovered | Open tabs may point to executions that no longer exist. |
| User opens URL in another session | Cookie/session does not match execution key | Current session's repository cannot find the execution. |
| Flow already ended | Execution is no longer an active flow | Old requests cannot resume a completed workflow. |

Errors from an evicted snapshot differ from errors where the execution no longer exists. When diagnosing, inspect the execution key, current session, repository state, and when the flow ended. Do not raise the snapshot limit if the real cause is session expiration or execution eviction via `max-executions`.

Additionally, browsers may display pages from cache when users click Back. Seeing HTML appear does not prove the snapshot still exists. Only when the user interacts further or the browser sends a request must the server restore the execution. Therefore, testing must rely on real requests and responses, not just observing a cached screen.

## 5. Designing data so snapshots stay lightweight

A snapshot can contain data in flow scope and the flow's state at save time. If an application puts huge form payloads, uploaded files, byte arrays, or request-bound objects into scope, each snapshot consumes extra storage.

Keep in the flow only the data needed to advance the workflow:

- Record or transaction identifiers.
- User selections needed in subsequent states.
- Concise business status.
- Metadata and references to documents stored in external systems.

Store large or long-lived data in the business storage layer, keeping only reference keys in the flow:

~~~java
public class CheckoutState {

    private String orderId;
    private String customerId;
    private String selectedDeliveryOption;
    private String draftReference;

    // Getters and setters
}
~~~

This example shows a flow holding an order ID, customer ID, delivery option, and draft reference. Attachment contents or full order payloads can live in business services. When restoring the flow, actions load required data by reference key.

Never store request-scoped objects or open resources such as `HttpServletRequest`, `InputStream`, JDBC connections, or `EntityManager`. They are unsuitable for state that may be persisted and restored in another request. For repositories requiring serialization, scoped objects must also be compatible with the implementation's serialization mechanism.

Lightweight snapshots reduce the cost of retaining multiple history steps while lowering error risks when sessions are saved or restored. Optimizing data size inside the flow is usually more beneficial than merely raising snapshot limits.

## 6. Handling when the browser returns to a lost snapshot

When a request references a snapshot that no longer exists, the application cannot reconstruct the old state from the execution key alone. Handle the restoration error at the request-dispatching or flow-handler layer to send the user to an understandable recovery page.

A recovery page should explain that the previous step is no longer available and provide safe paths forward, such as:

- Returning to the record listing or dashboard.
- Opening a new flow if business rules permit starting over.
- Reloading persisted data from the business system by record ID, if authorized.
- Contacting support if the workflow may have created a transaction whose display status is unclear.

Never automatically treat a request carrying an old execution key as a new flow. An old request might be a POST carrying a previously sent event or payload. Auto-launching a new flow from that request can misinterpret user intent or repeat business actions.

For operations with side effects such as payments, bookings, or record creation, ensure business services are idempotent. When a user returns to an old snapshot, never assume a previously committed operation is automatically undone. Flow snapshots reflect orchestration state, while business transactions follow their own lifecycle in the database or external systems.

A conceptual recovery flow can be structured as follows:

~~~mermaid
flowchart TD
    A[Request carrying old execution key] --> B[Repository looks up execution and snapshot]
    B --> C{Snapshot still exists?}
    C -->|Yes| D[Restore flow and process request]
    C -->|No| E[Classify restoration error]
    E --> F{Execution still exists?}
    F -->|Yes| G[Snapshot was evicted]
    F -->|No| H[Execution or session expired]
    G --> I[Display recovery page]
    H --> I
    I --> J[Listing page or intentional new flow launch]
~~~

Depending on version and integration, restoration errors may surface as exceptions in the `FlowExecutionRestorationFailureException` family. Handle exceptions at the proper web/flow-handler boundary and avoid exposing stack traces or internal execution keys to users. When implementing, verify the exact exceptions thrown by your Spring Web Flow version and map them to an appropriate error page.

## 7. Choosing snapshot limits based on user behavior

There is no single number fitting all flows. Start from user behavior:

| Workflow characteristics | How to choose the limit |
|---|---|
| Short form, 3–5 steps, small data | A moderate limit can cover normal backtracking history. |
| Long process, many review and edit steps | Consider increasing snapshot count to support deeper backtracking. |
| Flow holds lots of metadata or nested branches | Measure snapshot size and optimize data before raising limits. |
| Multiple concurrent flow executions in one session | Tune `max-executions` and `max-execution-snapshots` together. |
| Flow has irreversible business operations | Design confirmation, idempotency, and business recovery; do not rely on browser history to undo. |

Monitor retained snapshot counts, state size, restoration error counts, and how often users have to restart. If the repository uses server-side sessions, monitor session memory usage and concurrent sessions. If using another repository, monitor that implementation's storage size and snapshot retrieval latency.

Raising the snapshot limit can improve Back/Forward UX yet increases storage overhead. Test with representative load and step counts similar to real workflows before applying broad system-wide settings.

## 8. Testing when snapshots exceed limits

An integration test can configure a small limit, such as three snapshots per execution, to reproduce the error quickly:

1. Launch the flow and save the first execution URL.
2. Send events so the flow traverses more states than the limit.
3. Retain the execution URLs received by the browser at each step.
4. Use the same session/cookie to send a request to the oldest snapshot URL.
5. Verify the repository no longer holds that snapshot and the application renders the recovery path.
6. Send a request to the most recent retained snapshot URL and verify the flow can restore.
7. Launch a second flow to separately test the execution count limit.
8. Repeat with an expired session to distinguish session errors from snapshot errors.

Test matrix:

| Scenario | Expected outcome |
|---|---|
| Return to snapshot still within limit | Flow restores the exact state and data at that snapshot. |
| Return to old snapshot already evicted | Restoration error is handled; user receives recovery page. |
| Continue from latest snapshot | Flow continues normally and creates a new snapshot. |
| Exceed execution count limit | Old execution evicted per repository policy; not confused with an old snapshot inside an existing execution. |
| Session expired | Recovery page informs user the session or process expired. |
| User resends confirmation action | Business service does not create duplicate transactions. |
| Snapshot contains large data | Size and storage overhead measured; no unnecessary payloads saved. |
| Browser shows cached page | Real requests are still validated and handled properly when the user acts next. |

In tests, record the execution key and expected state at each step. Never use a brand-new session for the backtrack request, because that only tests failing to find an execution in a different session rather than testing snapshot eviction due to exceeding limits.

## 9. Long-term operational principles

Snapshots help Spring Web Flow restore state versions for browser history, yet the number of retained snapshots is bounded. When limits are exceeded, old URLs may remain in browser history while their server-side repository state is gone.

Configure `max-execution-snapshots` according to realistic backtrack depth and monitor state storage costs. Keep it distinct from `max-executions`, session timeouts, and flow completion. Keep flow scope lightweight with identifiers, metadata, and references to business data. When a snapshot is gone, present a clear recovery path and ensure business operations are never executed twice.

This design gives browser history predictable behavior, prevents flow executions from consuming excessive resources, and still gives users a clear way forward once a history step passes its retention window.
