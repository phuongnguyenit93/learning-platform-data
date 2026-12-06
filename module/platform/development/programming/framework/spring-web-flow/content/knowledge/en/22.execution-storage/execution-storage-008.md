# Limiting History with `max-execution-snapshots`

In the **Execution Storage** chapter, this lesson explains how to limit the snapshot history of a flow execution using the **`max-execution-snapshots`** attribute in Spring Web Flow. The **SPRING_WEB_FLOW** module uses states, events, transitions, and subflows to model multi-step journeys; the repository saves and restores executions between requests. Snapshots let the framework restore a paused state, supporting history navigation and processing subsequent requests against the exact execution. However, keeping too many snapshots increases storage footprint and state-management overhead.

**`max-execution-snapshots`** sets an upper bound on how many snapshots are retained for one flow execution. When history exceeds this cap, the oldest snapshots may be evicted from the execution's snapshot group according to repository policy. Consequently, this setting is a trade-off between how far back users can navigate and storage cost.

## What Is a Snapshot in the Execution Lifecycle?

A flow execution is one concrete run of a flow definition. Along the way, the user may visit multiple view-states, fire events, and transition repeatedly. When the flow pauses between requests, the repository can save a snapshot so the next request finds and resumes the execution. A snapshot captures the state needed to restore the flow at a point in time, according to the configured snapshot and repository mechanism.

Imagine an ordering workflow:

1. The user opens the flow and enters shipping info.
2. The flow transitions to the review screen.
3. The user goes back to edit the address.
4. The flow advances to payment selection.
5. The user returns to the review screen to adjust options.

Snapshots enable the repository to restore an earlier state when a request brings the matching execution key. Thus, the browser Back button or flow-supported back navigation can restore that context, provided the snapshot still exists and the request remains valid.

~~~mermaid
flowchart TD
    A["Flow execution starts"] --> B["State: shipping"]
    B --> C["Flow pauses / snapshot saved"]
    C --> D["State: review"]
    D --> E["Next snapshot"]
    E --> F["State: payment"]
    F --> G["Next snapshot"]
    G --> H["User goes back"]
    H --> I{"Target snapshot still retained?"}
    I -->|"Yes"| J["Repository restores execution"]
    I -->|"No"| K["Cannot restore old snapshot"]
    J --> L["Resume flow from matching state"]
~~~

A snapshot is server-side state data, not a browser screenshot. The browser may keep page markup in cache, yet displaying an old page does not prove the server still holds the snapshot to process a follow-up request. During navigation, the flow execution key and snapshot metadata managed by Web Flow are what the repository uses to locate the state to restore.

When snapshots are created depends on the pause/resume lifecycle and repository configuration. Never assume every button click or every transition guarantees exactly one snapshot. When measuring or testing, verify the behavior of your actual version and repository.

## What Does `max-execution-snapshots` Control?

The **`max-execution-snapshots`** attribute limits how many snapshots are retained in the history of a single flow execution. It prevents one journey's history from growing unbounded when users step through many screens or navigate back and forth repeatedly.

For instance, if the limit is 5, the repository retains at most 5 snapshots for the execution under its policy. When a new snapshot exceeds the cap, the oldest snapshot in history may be evicted. Recent snapshots can still be restored, whereas a URL or execution key pointing to an evicted snapshot will no longer work.

| Concept | Meaning | Scope |
|---|---|---|
| Flow definition | Blueprint of states, events, and transitions | Registered in the application |
| Flow execution | A concrete running instance of a flow | One in-progress or completed journey |
| Snapshot | State usable to restore an execution at a point in time | One checkpoint in an execution's history |
| `max-execution-snapshots` | Maximum number of snapshots kept for an execution | History cap per individual execution |
| Concurrent execution count | Number of distinct managed journeys | Repository/session scope and related config |

Distinguish the snapshot limit from the execution limit. One user can open multiple separate flow executions; each execution keeps its own snapshot history. **`max-execution-snapshots`** is neither the number of flows a user can open nor the maximum number of requests in a session.

## Configuring the Snapshot Limit

In Spring Web Flow XML configuration, you can declare the limit inside the flow execution repository element of the flow executor. The example below caps history at 5 snapshots per execution:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
            max-execution-snapshots="5" />
</webflow:flow-executor>
~~~

The namespace prefix in the example is **`webflow`**; the application must declare the Spring Web Flow namespace and schema matching its version. If a project uses a different prefix, the prefix name may differ, yet the configuration elements must still belong to the Web Flow namespace.

Choosing 5 is merely an example. The right number depends on journey length, how far back users need to navigate, snapshot size, concurrent users, and the storage backend. Never pick a number simply because it appeared in a documentation snippet.

If configuring the repository in Java or supplying your own repository bean, use the API/builder and properties matching your exact Spring Web Flow version. Do not mix XML configuration from one version with APIs from another. After configuring, verify the live repository actually receives the intended limit instead of merely checking that the config file contains the attribute.

## What Happens When the Limit Is Exceeded?

Suppose the limit is 3 and an execution records snapshots chronologically:

| Time | Action | History Retained After Action |
|---|---|---|
| T1 | Save first snapshot | S1 |
| T2 | Save second snapshot | S1, S2 |
| T3 | Save third snapshot | S1, S2, S3 |
| T4 | Save fourth snapshot | S2, S3, S4 |
| T5 | Save fifth snapshot | S3, S4, S5 |

When the fourth snapshot is saved, the oldest snapshot S1 drops out of the history group if the repository applies oldest-eviction to enforce the limit. Snapshots S2 and S3 remain retained alongside the new S4. Exact rules for when snapshots are created, whether the current snapshot is kept, and how old references are handled must be confirmed against your running implementation and version.

The consequence for users is that they can return across recent steps, but cannot assume every state from the start of the journey remains recoverable. If a user submits from a very old tab or replays a URL referencing an evicted snapshot, the repository will not find that snapshot. The application must handle this as an expired/invalid execution or snapshot: show a clear message, direct the user to a sensible starting point, or guide them to start a new journey.

Never try to recover by silently creating a new flow execution and binding it to the old URL. A new execution does not share the history, data, or business context of the expired execution.

## Choosing a Limit Based on Navigation Needs

A small limit reduces how far back users can navigate. A larger limit retains more checkpoints, at the cost of higher storage and serialization/deserialization overhead if the repository uses serialization.

| Flow Type | Characteristics | How to Choose a Limit |
|---|---|---|
| Short 2–3 step form | Few states, minimal deep backtracking | Can use a small limit after testing |
| Multi-step registration | Users often revise details in earlier steps | Retain enough history for common backtracking |
| Order checkout | Prices, inventory, and quotes can change over time | Keep moderate history; always re-verify latest business data |
| Long approval workflow | Many states and actions with business effects | Carefully weigh snapshots, access control, timeouts, and business state |
| Flow with large payloads | Snapshots contain large object graphs or collections | Prioritize trimming snapshot data and measuring cost before raising limits |

Raising the snapshot count is not always the best way to support returning users. If users need to keep a long-lived draft, persist the draft in a business data store with explicit ownership and expiration. Snapshots serve execution resumption; they are not durable record storage or a replacement for business history.

## Impact on Memory and Storage

A rough estimation looks at three factors:

- Number of flow executions managed concurrently.
- Average number of snapshots retained per execution, bounded by the configured limit.
- Average size of one snapshot.

Approximate storage load can be expressed as:

\[
\text{Snapshot storage} \approx
\text{execution count} \times
\text{snapshots per execution} \times
\text{average snapshot size}
\]

This is only an estimation model, not an exact measurement formula. The repository may use shared references, compression, dedicated storage structures, or additional overhead. If snapshots reside in the HTTP session, session size and passivation/replication mechanisms are also affected. If the repository stores state outside the session, measure storage capacity and backend latency.

Ways to reduce overhead:

- Put only data required to resume the flow into scopes.
- Avoid storing large entity graphs, files, streams, connections, or derived data that can be recomputed.
- Store IDs and compact DTOs instead of full domain aggregates.
- Pick scopes matching the true lifecycle; avoid keeping temporary data in conversation scope unless long sharing is needed.
- Measure real snapshot sizes and concurrent execution counts under load tests.
- Tune limits based on observed back-navigation patterns instead of guessing high numbers.

Snapshot caps limit the number of history checkpoints, but cannot fix an individually bloated snapshot. If each snapshot carries a heavy object graph, even a low limit can consume substantial resources.

## Relationship to Browser Back and Multiple Tabs

Users may click the browser Back button, open multiple tabs, or resubmit an old form. Those actions can send requests carrying stale execution keys or snapshot references. When history is capped, an idle tab may point to an evicted snapshot while a newer tab continues working normally.

Distinguish:

- **In-flow back:** a defined event such as **`backToShipping`** transitions the flow to an earlier state according to current business rules.
- **Browser Back:** the browser returns to a cached URL or page; the next submission may reference an old snapshot.
- **Opening a new tab:** may start a new flow execution or resume an existing one depending on the URL opened.
- **Resubmitting an old form:** may send events or data belonging to a state that is no longer valid.

For critical operations like order confirmation or payment, never rely on snapshot history to guard business integrity. Services must check current status, ownership, and validity; actions prone to duplicate submission need proper idempotency protection.

## Testing the `max-execution-snapshots` Limit

Test both snapshot retention and behavior when history exceeds the limit. An integration test scenario can follow these steps:

1. Configure the repository with a small limit, such as 3.
2. Launch the flow and step through enough states to create multiple snapshots under the real lifecycle.
3. Record the execution keys or URLs corresponding to inspectable snapshots.
4. Continue advancing to create snapshots beyond the limit.
5. Attempt to restore a snapshot still within history and confirm both state and data restore accurately.
6. Attempt to access an older snapshot evicted from history and confirm the app handles the invalid state gracefully.
7. Exercise a second flow execution to verify one execution's history limit does not leak into or corrupt another's data.
8. Repeat with larger snapshot payloads and concurrent executions to observe memory, session size, or external store load.

When testing, do not simply count button clicks. Some requests may not create a new snapshot depending on pause/resume points and configuration. Identify the actual snapshots produced by the repository and test the limit against that real history.

### Suggested Test Matrix

| Scenario | Expected Result |
|---|---|
| Snapshot count below limit | Created snapshots remain restorable with valid keys |
| Snapshots exceed limit | Retained snapshot count does not exceed configured cap |
| Accessing an evicted old snapshot | Request is handled cleanly as an expired/invalid snapshot or execution |
| Resuming the latest snapshot | Flow restores exact state and data |
| Two independent executions | Each execution's history is managed separately |
| Large snapshot payload | Storage load is measured and stays within operational budget |
| User reopens an old tab | Application responds safely when referenced snapshot is gone |

## Handling Snapshots That No Longer Exist

When an old snapshot is evicted, requests fail because the repository cannot restore the referenced state. Depending on configuration, this surfaces as a missing/expired flow execution or snapshot exception. Never catch a generic exception and silently spawn a fresh execution, as that can trick the user into thinking their prior input was preserved.

A proper handling approach:

1. Log the flow ID, execution key in a security-compliant form, and error type; avoid logging sensitive form fields.
2. Determine whether the request targeted an expired snapshot, a completed execution, or a non-existent execution.
3. Display a message explaining that the previous session/checkpoint is no longer available.
4. Provide a link to start over or recover a business draft if the application saves drafts separately.
5. For write operations, verify business state to prevent duplicate execution or overwriting newer data.

If the app persists durable drafts, you can use the draft ID to launch a fresh flow execution after checking authorization. That starts a new journey seeded from saved draft data, rather than resurrecting an evicted snapshot.

## Common Configuration and Operational Issues

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Users cannot go back many steps | Older snapshots evicted by limit | Check limit, actual snapshot count, and snapshot references |
| Session footprint grows rapidly | Limit too high or snapshots hold oversized data | Measure snapshot size, trim object graphs, adjust limit |
| Setting appears ignored | Attribute on wrong element/namespace, or executor uses a different repository | Check schema/version and the actual repository bean |
| Errors when using an old tab | URL references an evicted snapshot | Inspect repository exceptions and expired-execution handling |
| New flow impacted by another flow | Confused snapshot limit with execution limit or shared non-isolated keys | Verify repository scope and execution isolation |
| Snapshot restores stale business data | Snapshot captures only prior-moment state | Reload and re-verify authoritative business data before final actions |

In particular, never raise the limit just to mask oversized snapshots or scope leaks. First inspect what data is retained inside executions, when snapshots are created, and which repository manages them.

## Limit Selection Checklist

Before rolling out a **`max-execution-snapshots`** setting, review:

- [ ] Identified the exact repository implementation used by the flow executor.
- [ ] Confirmed the configuration attribute matches the project's Spring Web Flow version.
- [ ] Identified how many steps users typically need to backtrack.
- [ ] Measured snapshot size and concurrent execution counts.
- [ ] Selected a cap balancing navigation UX and storage budget.
- [ ] Tested both retained snapshots and evicted old snapshots.
- [ ] Handled URLs/tabs pointing to non-existent snapshots cleanly.
- [ ] Separated snapshots from durable business draft persistence.
- [ ] Tested multiple tabs, resubmissions, and repeatable business actions.
- [ ] Monitored session size, memory, or storage backend after rollout.

## Key Takeaways

- **`max-execution-snapshots`** caps how many historical snapshots are retained for a single flow execution.
- When the limit is exceeded, old snapshots may be evicted; requests pointing to those snapshots can no longer restore that state.
- The snapshot limit differs from the concurrent execution limit and differs from durable business draft persistence.
- Pick a value based on backtracking needs, snapshot payload size, concurrent user load, and repository mechanics.
- Test retained snapshots, evicted snapshots, multiple executions, and submissions from stale tabs.
- Re-verify authoritative business state on the server before critical actions; snapshots never replace authoritative business records.
