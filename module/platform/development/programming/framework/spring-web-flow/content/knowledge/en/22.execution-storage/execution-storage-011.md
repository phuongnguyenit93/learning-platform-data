# Cleaning Up Executions on Completion or Limit Overflow

Spring Web Flow manages multi-step web journeys using flow executions. An execution can traverse multiple view-states, action-states, transitions, and subflows before finishing. While paused waiting for the user, the application must store execution state so the next request can continue at the right step. When the flow ends or when a user opens too many concurrent journeys, stored data must be cleaned up according to an explicit policy.

Cleaning up executions avoids keeping finished state around too long, caps session or store footprint, and bounds the number of snapshots kept for back navigation. You must distinguish three scenarios: a root execution finishing, an older execution evicted when exceeding limits, and an older snapshot evicted within a still-active execution. Each scenario has a different lifecycle and impact.

## 1. Why Are Flow Executions Stored?

When a user sends an event from a `view-state`, Spring Web Flow resumes the execution, performs binding, validation, actions, and transitions. If the flow pauses at another `view-state`, the execution is saved so a later request can restore and continue it. The repository is responsible for saving, locating, and removing executions by key.

In a Spring MVC application, the high-level flow looks like this:

~~~text
HTTP request
     |
     v
FlowHandlerMapping
     |
     v
FlowHandlerAdapter
     |
     v
FlowExecutor
     |
     v
FlowExecutionRepository
     |
     +---- load saved execution
     |
     v
Flow execution resumes
     |
     +---- pauses at view-state
     |          |
     |          v
     |     save execution / snapshot
     |
     +---- root flow ends
                |
                v
          remove finished execution
~~~

**`FlowExecutionRepository`** is the storage layer used by the executor to manage executions. With the default HTTP-session-backed repository, state is tied to the user's session. Another repository may store snapshots in a database or storage backend suited to the deployment architecture.

The repository does not just store form fields. It stores the state needed to reconstruct flow progress, including flow sessions, current state, scopes, and snapshot metadata. Thus, an execution kept alive after it is no longer needed consumes far more resources than a single variable.

## 2. Distinguishing `FlowExecution`, `FlowSession`, and Snapshots

These three concepts are related but not interchangeable:

| Component | Meaning | Lifecycle |
|---|---|---|
| **FlowExecution** | One runtime execution of a flow resumed by the browser across requests. | From launching the root flow until the root flow ends or the execution is evicted. |
| **FlowSession** | One running invocation of a flow inside an execution; a subflow creates a child session inside its parent session. | Can finish when the subflow returns while the overall execution continues. |
| **Execution snapshot** | Point-in-time capture of execution state at a pause point. | Retained within snapshot limits to support continuation or back navigation. |

For example, a booking flow calls an address-collection subflow. When the subflow finishes, the subflow's `FlowSession` closes and the parent flow resumes. That is **not** the time to delete the entire `FlowExecution` because the user is still mid-journey in booking.

By contrast, when the root flow reaches an `end-state`, the entire journey completes. The executor handles the final outcome and the repository removes the finished execution per its lifecycle contract. Always distinguish ending a subflow from ending the root flow before applying cleanup policies.

Snapshots also differ from executions. Evicting an old snapshot drops only one historical checkpoint; it does not necessarily end the active execution. This is an important mechanism when limiting how far back a user can navigate within one journey.

## 3. Cleaning Up Executions When the Root Flow Ends

When the root flow reaches an `end-state`, the execution no longer needs to be resumed by another flow request. The executor and repository manage this completion lifecycle, including removing the finished execution from the store per the repository's contract.

Rules to follow:

- Let flows terminate through an `end-state` and let `FlowExecutor` manage the execution lifecycle.
- Never manually delete the execution from a business action while the flow still needs to process outcomes or run remaining transitions.
- If results must pass back to Spring MVC, declare outputs on the `end-state` and handle outcomes in the flow handler per your integration.
- Persist any business data that must outlive the flow into a database or dedicated business store. Never rely on a finished execution as long-term record storage.
- Design ending actions to be safe if re-invoked, since requests may retry or responses can drop after business data commits.

Simple flow example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="saveBooking"/>
    </view-state>

    <action-state id="saveBooking">
        <evaluate expression="bookingService.confirm(booking)"/>
        <transition on="success" to="bookingConfirmed"/>
        <transition on="rejected" to="reviewBooking"/>
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id"/>
    </end-state>
</flow>
~~~

When the flow reaches **`bookingConfirmed`**, the journey ends and the **`bookingId`** output can be consumed by the Spring MVC integration. If the booking must be queried later, the service must persist it in the business data store. Cleaning up the flow execution must never remove a committed booking record.

If the flow ends due to cancellation or a business error, use dedicated `end-state` nodes to represent those outcomes. Before ending, release any temporary business holds such as time-limited reservations or application-managed locks. Repository execution cleanup does not automatically know how to undo external resources.

## 4. Limiting Executions in a Conversation

Users can open multiple flow executions within one conversation/session context, such as opening multiple booking tabs. Keeping all executions indefinitely causes session or repository storage to grow continuously.

Spring Web Flow lets you limit retained executions in a conversation/session using **`max-executions`** in the flow executor configuration. When the cap is exceeded, the oldest execution in the group may be evicted per default repository policy to make room for the new execution.

XML configuration example:

~~~xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry"
                       max-executions="5"
                       max-execution-snapshots="15">
</webflow:flow-executor>
~~~

In this example:

- **`max-executions="5"`** limits the number of flow executions retained in one conversation/session context.
- **`max-execution-snapshots="15"`** limits the number of snapshots retained per execution.

These numbers are examples only. Pick limits based on flow payload size, typical concurrent tabs opened by users, session capacity, and back-navigation needs. Never treat this limit as a server-wide execution cap; it applies per repository-managed conversation/session context.

When an overflow execution is evicted, the older tab can no longer resume. If the user switches back to that tab, the application may report that the execution no longer exists or prompt them to restart the journey. Account for this in UX design, especially for long workflows.

## 5. Limiting Snapshots Within One Execution

While a flow runs, the repository can retain snapshots at execution pause points. Snapshots support resuming flows via execution keys and configured back navigation, though every snapshot consumes memory or storage space.

The **`max-execution-snapshots`** attribute caps how many snapshots are retained for one execution. When the count exceeds the cap, the oldest snapshot may be evicted. The active execution can still continue from the latest valid snapshot.

For example, a user hits 20 pause points in one flow while the limit is 15 snapshots. The repository can evict older snapshots to retain only the most recent set. This bounds how far back users can jump in that flow's history.

| Limit | Scope | When Exceeded |
|---|---|---|
| **max-executions** | Executions in one conversation/session | Oldest execution may be evicted from the context. |
| **max-execution-snapshots** | Snapshots of one execution | Oldest snapshot may be evicted; the execution itself keeps running. |

Do not set both limits to the same number mechanically. One user might open only one execution yet step through dozens of screens; there the snapshot limit dominates. Conversely, a user might open many short flows across tabs; there the per-session execution limit matters more.

## 6. Choosing Limits Based on Data and UX

Limits that are too low can cause users to lose an open journey when launching another flow or prevent stepping backward. Limits that are too high inflate session size, snapshot count, and restoration overhead.

When picking values, weigh:

- **Execution size:** storing large objects, collections, or unnecessary data in flow scope makes every snapshot expensive.
- **Actual tab counts:** do users routinely open multiple parallel workflows?
- **Journey length:** does the flow have many `view-state` or pausing steps?
- **Back-navigation needs:** do users need to jump back many steps, or only continue from the latest step?
- **Business nature:** can an evicted journey be restarted safely, or must a draft be recovered from the database?
- **Session capacity:** if sessions are stored externally or replicated across nodes, large snapshots raise network transfer and restoration costs.

Store only the minimum data needed for the journey in flow scope. Persist large payloads or long-lived business data in the database and keep only reference keys in the flow. This shrinks execution size and makes snapshot limits predictable.

## 7. Cleaning Up Executions When Sessions Expire

With the default repository storing state in the HTTP session, when a session is invalidated or expires, the servlet container reclaims session data. Any executions attached to that session can therefore no longer resume.

However, do not confuse session timeout with per-execution expiration policies:

- Session timeout applies to the entire session per web app or servlet container settings.
- **`max-executions`** caps execution count in a conversation/session context, not execution lifetime.
- **`max-execution-snapshots`** caps snapshots per execution, not snapshot lifetime.
- Custom repositories backed by a database or cache must define their own TTL policies and expired-record cleanup jobs.

If an application uses an out-of-session repository, implement a way to identify expired entries and clean them safely. You can use store-native TTLs or a scheduled cleanup job to delete expired records. Such a job must distinguish active executions from finished or overdue ones, and coordinate with locking so it never deletes an execution another request is actively resuming.

Never run a naive delete based purely on creation timestamp if it could wipe an active execution. Track an updated timestamp or lifecycle status, base expiration on product rules, and verify state inside a transaction before deleting.

## 8. Custom Repositories and Cleanup Responsibilities

A custom repository may store execution snapshots in a database, distributed cache, or another storage backend. Regardless of implementation, it must uphold core responsibilities:

1. Save paused executions with a key usable for resumption.
2. Load the matching execution when given a valid key.
3. Update snapshots following the repository's concurrency rules.
4. Remove executions when the root flow finishes or when quota policies require eviction.
5. Evict old snapshots when the snapshot limit is exceeded.
6. Purge expired records when sessions or TTLs expire.
7. Coordinate concurrent requests so one request cannot overwrite or delete newer state.

Save, update, and delete operations must remain consistent. If two requests resume one execution simultaneously, the repository needs locking or versioning to prevent out-of-order snapshot writes. If one request is processing while another deletes the execution, outcomes must be well-defined and leave no orphan records.

Never delete repository records directly from controllers or business actions by forging keys. `FlowExecutor` owns the execution lifecycle; out-of-band deletion can break subsequent requests or wipe state the executor is actively modifying.

If customizing a repository, implement the exact API for your Spring Web Flow version and keep key parsing, locking, snapshotting, saving, and removal consistent. Never assume key formats or internal storage schemas are stable across versions.

## 9. Handling Users Returning to a Cleaned-Up Execution

Once an old execution or snapshot has been removed, the browser may still hold an old URL or execution key. Any returning request will fail to find the corresponding state.

The application should respond clearly:

- Inform the user that the journey has expired or is no longer available.
- Offer a link to restart the flow from the beginning.
- If business rules allow, load a draft persisted in the database and start a new flow from that data.
- Never silently spin up a blank execution pretending it holds the old tab's state.
- Never expose internal keys, snapshot contents, or other executions' data in error pages.

For write-heavy flows, ensure restarting does not duplicate transactions. Use stable business identifiers and service-layer idempotency where needed. An execution having been cleaned up does not prove the prior transaction rolled back; it may have committed before the flow finished or before a response was lost.

## 10. Monitoring and Operating Cleanup Policies

To judge whether limits fit production traffic, track operational metrics:

- Retained executions per conversation/session or user at an appropriate aggregate level.
- Average snapshot count and snapshot payload size.
- Number of executions evicted due to **`max-executions`**.
- Number of snapshots evicted due to **`max-execution-snapshots`**.
- Number of requests failing to find an execution or old snapshot.
- Size of session store, cache, or execution database table.
- Errors during execution save, restore, or cleanup.

You can use `FlowExecutionListener` to observe lifecycle events such as flow session start, end, or execution exceptions, depending on callbacks in your library version. Listeners are ideal for logging, metrics, and auditing. Avoid using listeners as a substitute for the repository to manually delete stored data already managed by the framework.

Logs should record flow ID, a safely masked/controlled execution key, state or outcome, and timestamp. Never log entire flow scopes or personal data. When tracking quota evictions, separate evicted executions from evicted snapshots so teams do not falsely conclude users lost entire journeys.

## 11. Testing Execution Cleanup Policies

Testing must cover both executor and repository behavior, not merely verify a configuration attribute value:

1. **Normal flow completion.** Verify the root flow reaches an `end-state`, required outputs are handled, and the execution can no longer be resumed as active.
2. **Subflow completion.** Verify the child session closes while the parent flow continues and the overall execution is not deleted.
3. **Exceeding `max-executions`.** Open more executions than the limit in one conversation/session context; verify the oldest execution is evicted per policy while newer executions resume cleanly.
4. **Exceeding `max-execution-snapshots`.** Generate multiple snapshots in one execution; verify older snapshots drop while the latest execution keeps working.
5. **Reusing an expired key.** Verify the request gets a controlled response and guides the user to restart.
6. **Session expiration.** Verify session-bound executions cannot be restored after session invalidation.
7. **TTL-backed repository.** Verify cleanup jobs delete only expired executions and leave active ones untouched.
8. **Concurrent requests.** Simulate a request resuming a flow while cleanup runs; verify active executions are never deleted mid-flight.
9. **Failure after business commit.** Simulate a dropped response after the service writes data; verify execution cleanup does not cause duplicate transactions when the user restarts.
10. **Observability.** Confirm logs and metrics distinguish execution evictions from snapshot evictions.

At the integration level, inspect repository behavior after each scenario via public APIs or framework test utilities. Avoid coupling tests to internal session layouts or key encoding unless part of the documented API contract.

## 12. Process for Selecting and Rolling Out Cleanup Policies

When configuring execution storage for an application, follow these steps:

1. Identify the repository in use and the conversation/session scope it manages.
2. Distinguish root flows, subflow sessions, and snapshots to clarify what must be retained.
3. Set **`max-executions`** based on how many parallel journeys users legitimately keep open.
4. Set **`max-execution-snapshots`** based on back-navigation depth and state size.
5. Trim data inside flow scope; move long-lived business data to a dedicated store.
6. Verify root flows terminate through `end-state` nodes and the executor drives execution cleanup.
7. If using an out-of-session repository, add TTL or concurrency-safe cleanup jobs.
8. Design expiration messages and restart paths for stale execution keys.
9. Monitor storage size, eviction rates, and restoration errors to tune limits.
10. Test flow completion, subflows, limit overflow, session expiration, and concurrent requests.

## 13. Key Takeaways

`FlowExecutor` and `FlowExecutionRepository` work together to manage execution lifecycles. When a root flow finishes, the execution is removed according to repository lifecycle rules. **`max-executions`** caps executions per conversation/session context; **`max-execution-snapshots`** caps snapshots per execution. Exceeding limits evicts old executions or old snapshots, with distinct user impacts.

A subflow ending does not end the overall flow execution. Session timeouts also differ from execution caps and snapshot caps. With custom repositories, implement safe TTL or cleanup jobs, control concurrent access, and provide clean restart flows when keys expire. Monitoring storage usage and testing overflow scenarios keeps execution storage stable across multi-step Spring Web Flow applications.
