# Estimating Memory by Session, Execution, and Snapshot Count in Spring Web Flow

## 1. The Operational Challenge of a Multi-Step Flow

In **Spring Web Flow (SWF)**, journeys such as ordering, registration, profile submission, or scheduling typically consist of multiple `view-state`s. The user fills out a form, sends an `event`, and the framework executes a `transition`, calls a service, and pauses to wait for the next step. To resume at the exact step, Web Flow must preserve or restore the **flow execution** along with its associated state. Some repository configurations also store **snapshots** to restore specific points of an execution.

With 100 concurrent users, memory load may be very small. However, when there are thousands of users, each opening multiple tabs and each execution retaining multiple snapshots containing large business objects, memory can grow rapidly even if requests per second do not change much.

Three key questions for capacity planning:

1. How many concurrent **HTTP sessions** exist per node, and how many sessions actually have active flows running?
2. On average and at peak, how many **flow executions** remain stored per session?
3. How many **snapshots** does each execution retain, and what is the actual data size of each snapshot?

This lesson builds an estimation model, shows how to collect measurements, how to choose safe limits, and what to monitor when operating Spring Web Flow. The illustrative numbers are assumptions, not framework defaults.

## 2. Distinguishing Session, Flow Execution, and Snapshot

### 2.1. HTTP Session

An **HTTP session** is tied to the context of a browser/user over a period of time. An application can store login data, UI preferences, shopping carts, and other attributes in the session. With common repository configurations, Web Flow executions are also stored in or referenced through the session.

An HTTP session may:

- Have not started any flow yet.
- Be running one flow and paused at an input step.
- Have multiple independent executions because the user opened multiple journeys or multiple tabs.
- Still exist after a flow has ended, because the HTTP session timeout differs from the execution lifecycle.

Therefore, **session count does not equal execution count**. You should not assume each user has only one active flow running.

### 2.2. Flow Execution

A **flow definition** is the blueprint of states, events, and transitions. A **flow execution** is a running instance of that blueprint, with its current state, execution context, and data in scopes such as `flowScope`, `viewScope`, and `conversationScope`.

As the user fills out forms step by step, an execution may hold a form object and intermediate data. If you place a list of thousands of records, Hibernate entities with large relationships, or uploaded file contents into `flowScope`, the execution risks holding a large object graph in memory. A **subflow** call is typically part of the current journey/execution; do not automatically count each subflow as an HTTP session or an independent execution.

### 2.3. Snapshot

A **snapshot** is a representation of an execution's state at a point in time, used for the corresponding restore/resume mechanism. Depending on the version and execution repository implementation, snapshot data may be stored in serialized form, as object graphs, or in other internal structures; one or more copies may be retained.

Snapshots can help handle multi-step interactions and certain Back/Refresh scenarios, but **you should not assume by default** that every repository retains full history or that every snapshot can be restored after the session expires.

```mermaid
flowchart TD
    A["HTTP session A"] --> E1["Execution checkout #1"]
    A --> E2["Execution profile #2"]
    E1 --> S11["Snapshot 1"]
    E1 --> S12["Snapshot 2"]
    E1 --> S13["Snapshot 3"]
    E2 --> S21["Snapshot 1"]
    B["HTTP session B"] --> E3["Execution checkout #3"]
    E3 --> S31["Snapshot 1"]
```

In the diagram, A has two executions; checkout #1 has three snapshots. The number of retained snapshots **does not necessarily equal the number of times the user clicks Next**: it also depends on how the repository writes snapshots, whether states use redirects, retention policies, and the validity of older snapshots.

| Unit | Represents | Measurement Question |
| --- | --- | --- |
| HTTP session | Server-maintained user context | How many sessions are alive on the node? |
| Flow execution | A running/stored Web Flow journey | How many executions per session? |
| Snapshot | A saved state point of an execution | How many snapshots does each execution retain? |
| Scope data | Object graph participating in flow state | How many actual bytes does each snapshot/object graph occupy? |
| Repository | Storage location and execution restore mechanism | Does data reside in node heap, an external cache, or elsewhere? |

## 3. Memory Estimation Model

If executions/snapshots are kept in the **application node's heap** (a common configuration when using local HTTP sessions), you can start with an approximate formula:

```text
M_flow ≈ S × [B + E × (X + K × D)]
```

Where:

- `S`: number of concurrent **HTTP sessions** considered for flow storage on the node at the time being planned for. If measuring all sessions, `B` must include sessions without executions and `E` is the average number of executions across all those sessions.
- `B`: average baseline memory per session **excluding executions/snapshots** that is still counted toward the budget (session attributes, metadata, etc.).
- `E`: average number of stored **flow executions** per session in the set `S`.
- `X`: average overhead per execution **beyond the data already accounted for in snapshots** (keys, management records, pointers, etc.).
- `K`: average number of snapshots actually retained per execution.
- `D`: **incremental retained heap footprint** of a single snapshot, after accounting for the storage/serialization mechanism and object sharing.

This is a **preliminary linear model** to identify the factors driving capacity. Do not double-count shared objects if you have already measured retained size across the heap graph. If the repository keeps the active instance outside of snapshots, include that part in `X` or add a separate item.

**The formula for the node's total budget** must also include the application and the JVM:

```text
Heap required for peak load
    ≈ M_flow_peak
      + heap for application/caches independent of Web Flow
      + temporary memory during deserialize/bind/validate/render
      + headroom for variance and GC

Process memory (RSS)
    ≠ JVM heap
    = committed heap + metaspace + thread stacks + direct buffers
      + native/JIT/GC and other parts (approximate)
```

Taking only `M_flow` and setting `-Xmx` to that value is wrong because the heap also holds the rest of the application. If using Redis, a database, or a remote session store, long-lived state resides outside the node's heap, yet it still incurs **temporary objects in the JVM, serialization, caches, network traffic, and storage capacity in the external store**. You must adapt the model to where data is actually held.

### 3.1. Why Is Snapshot Size Hard to Determine?

There is no universal figure such as "each Spring Web Flow snapshot costs N KB" for all applications. For example, a `RegistrationForm` with 5 short strings is vastly different from an `OrderForm` carrying 500 line items, base64 images, or an object graph with lazy-loaded relationships.

The size also depends on:

1. Data kept in `flowScope`, `viewScope`, `conversationScope`, and related variables.
2. Snapshot representation: serialized byte array, object graph, copies, or auxiliary structures.
3. Serializer, compression mechanism, Java object overhead, degree of duplication, and reference sharing.
4. Number of concurrently retained snapshots; older snapshots may contain larger versions of data than the current one.
5. Whether the repository/cache/session replication stores additional copies.

For example, a 2 MiB user-uploaded file placed directly into `flowScope` can cause snapshot sizes to balloon dramatically. With multiple snapshots, the impact can be massive. A more sensible approach is to place the file in appropriate storage and keep only a **file ID or minimal metadata** in the flow.

## 4. Capacity Calculation Example Using Controlled Assumptions

Suppose the operations team measures at peak hours on **a single node**:

| Parameter | Assumed Value | Notes |
| --- | ---: | --- |
| `S` – concurrent sessions | 2,000 | Sessions accounted for in the budget |
| `B` – baseline per session | 12 KiB | Excluding executions and snapshots |
| `E` – executions/session | 1.4 | Average; multiple tabs can increase this |
| `X` – metadata/execution | 16 KiB | Excluding snapshots |
| `K` – snapshots/execution | 12 | Average retained count, not transition count |
| `D` – retained footprint/snapshot | 28 KiB | Assumed measurement in a test environment |

Substituting into the formula:

```text
M_per_session
  = 12 + 1.4 × (16 + 12 × 28)
  = 12 + 1.4 × 352
  = 504.8 KiB

M_flow
  = 2,000 × 504.8 KiB
  = 1,009,600 KiB
  ≈ 985.9 MiB
  ≈ 0.963 GiB
```

If you apply a **30% planning margin specifically for this estimate**, the adjusted budget is:

```text
M_flow_with_margin = 985.9 MiB × 1.30 ≈ 1,281.7 MiB ≈ 1.25 GiB
```

This is not yet a valid `-Xmx` for the JVM: you still need to add heap for the Spring container, web requests, caches, rendering, temporary objects, and account for heap utilization/GC targets.

### 4.1. When Reducing the Snapshot Count

Keeping all assumptions unchanged while reducing the **average snapshots** from `K = 12` down to `K = 4`:

```text
M_per_session
  = 12 + 1.4 × (16 + 4 × 28)
  = 12 + 1.4 × 128
  = 191.2 KiB

M_flow
  = 2,000 × 191.2 KiB
  = 382,400 KiB
  ≈ 373.4 MiB

Difference ≈ 985.9 - 373.4 = 612.5 MiB
```

This example shows that **snapshot retention** can dominate memory consumption. However, reducing snapshots can also alter Back/Refresh/resume behavior for old URLs. Therefore, you must test user behavior before restricting snapshots in production.

### 4.2. When Session Count Spikes

If all metrics above remain the same but concurrent sessions jump from 2,000 to 3,000, the baseline estimate becomes:

```text
3,000 × 504.8 KiB ≈ 1,479.0 MiB ≈ 1.44 GiB
```

Real-world load is often not strictly linear: a spike can keep more flows in state longer, increase temporary memory when deserializing many executions simultaneously, or trigger heavy GC activity. The model provides an initial estimate; **load testing with production-like traffic and usage patterns** is what confirms load capacity.

## 5. Estimating from User Behavior

You should not simply multiply "logged-in users" by one execution. Analyze how users actually interact:

- Flow entry rate and drop-off rate at each step.
- Time an execution spends in a view-state waiting for an event.
- Number of concurrent tabs/flows within the same HTTP session.
- Frequency of Back/Refresh or leaving forms open for a long time before continuing.
- Session timeout, execution lifetime, and repository limit policies.
- Traffic bursts such as promotions, batch registration openings, or submission deadlines.

For example, if 100 new flows start per minute and a flow remains active for an average of 15 minutes, under steady-state conditions you can estimate roughly **1,500 active executions** via throughput × lifetime. This is a behavioral-level estimate and has not yet been converted into HTTP session count, since one session may hold multiple executions and completed flows may no longer be stored.

For sizing, prepare **at least two scenarios**:

| Scenario | Data Used | Goal |
| --- | --- | --- |
| Normal | Average sessions, typical tab count, normal snapshots | Understand regular operating cost |
| Peak hours | Peak concurrent sessions, many waiting flows, accumulated snapshots | Verify heap/GC before overload |
| Reasonable worst case | Multiple tabs running, long flows, large forms, many old snapshots | Verify repository limits and recovery behavior |

Use **p50/p95/p99** distributions for executions/session, snapshots/execution, and footprint/snapshot. Do not multiply the p95 of each component together and claim it is the total load p95: the distributions are correlated, so a better approach is to measure total footprint/session across realistic samples and test extreme scenarios separately.

## 6. Configuring Execution and Snapshot Limits

Spring Web Flow provides a **flow execution repository** mechanism. In XML namespace configurations of supported versions, you may encounter configuration like:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="10" />
</webflow:flow-executor>
```

Design meaning:

- `max-executions` limits the number of executions that can be kept for a repository/session context under the corresponding mechanism.
- `max-execution-snapshots` limits the number of snapshots kept for an execution for repositories that support snapshot history.

**Verify the namespace syntax, defaults, specific semantics, and implementation support in your exact Spring Web Flow version**. The XML snippet illustrates two operational tuning knobs, not a mandatory optimal configuration. When using Java configuration or a custom repository, equivalent properties may be configured differently.

### 6.1. A Limit Does Not Equal Actual Usage

Setting `max-execution-snapshots="10"` **does not mean every execution always retains 10 snapshots**. Newer executions may have fewer; some repositories may only keep the latest snapshot or store them differently. In the formula, `K` must be the **measured retained count**, while the configured value is an upper bound to test against.

Similarly, a limit of `max-executions="5"` does not mean every session always has five executions. A user might open only one flow. Also keep in mind that hitting the limit may evict older executions depending on the implementation; continuation URLs in older tabs may fail.

### 6.2. Trade-offs When Setting Limits Too Low

| Change | Expected Benefit | Impact Requiring Testing |
| --- | --- | --- |
| Reduce snapshots/execution | Reduces retained state history | Back/Refresh or old view links may fail to resume |
| Reduce executions/session | Prevents keeping too many flows across tabs | Users may lose executions in older tabs |
| Reduce session timeout | Reclaims idle session data faster | Users filling out long forms time out before finishing |
| Remove large data from `flowScope` | Reduces footprint of every snapshot holding that data | Requires reloading data and handling source changes |
| Choose another repository/store | Shifts state storage location and scaling model | Adds serialization, network, latency, failure modes |

Proper optimization balances **Back/Next experience, business requirements, and storage budget**. Do not simply raise timeouts or snapshot limits to mask resume errors while ignoring the impact on RAM.

## 7. Reducing Data Size Inside an Execution

In most long flows, snapshot size is heavily influenced by what objects the application places in scope.

### 7.1. Keep Only Enough Data for the Next Step

For example, avoid keeping an entire large list loaded from the database in `flowScope`:

```java
// Illustrating the business idea: do not put an entire large graph into the flow.
List<Product> catalog = productService.findAllWithDetails();
// If catalog is stored in flowScope, snapshots can bloat.
```

Instead, keep a small identifier:

```xml
<set name="flowScope.selectedProductId"
     value="requestParameters.productId" />
```

After validating and converting the ID type, the service can reload the product information at the step where it is needed. This shifts part of the cost from memory to queries/caching; benchmark to find the right choice. For transaction-critical data, the service must still verify product price and status at confirmation time.

### 7.2. Distinguish Form Models from Business Entities

A compact `CheckoutForm` containing `addressId`, `deliveryOption`, and `paymentMethodId` is usually far better than directly holding an entity graph containing customer, items, addresses, invoices, and transaction history. Use a DTO/form object containing only the fields needed for the journey.

Avoid storing in a flow:

- Large ORM entity graphs or improperly initialized proxies.
- Uploaded image/document byte arrays or base64 contents.
- Paginated query results of thousands of objects.
- Streams, connections, resource handles, or references to request/response.
- Objects containing sensitive data unnecessary for subsequent steps.

If the repository serializes executions, retained objects must be compatible with the actual serialization mechanism. Placing services, connections, or non-serializable resources into state can cause snapshot/resume errors.

### 7.3. Choose Scope by Lifecycle

| Scope / Data Type | Appropriate Usage | Impact When Overused |
| --- | --- | --- |
| `requestScope` | Data used within a single request/event | Not retained for long-term steps; low long-term accumulation risk if lifecycle is right |
| `viewScope` | State of the current view-state | May contribute to the current state's snapshot |
| `flowScope` | Data needed across states | May appear in multiple snapshots of the same execution |
| `conversationScope` | Shared data across a conversation/related flows | May outlive a subflow; requires explicit management |
| Database / object storage | Drafts, large documents, durable business data | Must handle reloading, consistency, and access control |

Changing scopes must follow business semantics: moving data needed in a later state into `requestScope` just to reduce heap will cause data loss and flow errors. When using **subflows**, declare explicit input/output mappings so large objects are not retained inadvertently.

## 8. How to Measure Footprint in a Test Environment

The best estimates must be based on **measurements of your actual application**, repository, and JVM version. You can execute a step-by-step measurement procedure:

1. Establish a baseline once the application has started cleanly with no active Web Flow executions; measure heap used/committed, GC, and baseline session memory.
2. Run a scenario creating N sessions, each starting one execution and stopping at the first state; measure changes after the JVM stabilizes.
3. Advance executions through multiple steps to vary the snapshot count; simultaneously record the actual number of snapshots retained by the repository.
4. Have a subset of sessions open two or three parallel flows; measure changes in executions/session and retained heap.
5. Test small forms, large forms, long inputs, Back/Refresh, timeouts, and flow ends; observe memory released when executions are evicted.
6. Repeat with a workload featuring realistic think time, peak traffic, and production-like payload distributions.

Note that **`Runtime.totalMemory() - Runtime.freeMemory()` only shows heap used at a point in time**, and does not tell you how much a single snapshot costs. Use Java Flight Recorder, a heap profiler, heap dumps, and retained-size analysis tools to identify the object graphs held by the repository/session. Collect heap dumps in controlled environments because dumps may contain sensitive user data.

### 8.1. Measuring from Two Perspectives

**Web Flow logical perspective**:

- Live sessions, sessions with executions, executions/session.
- Snapshots/execution, number of ended executions not yet reclaimed.
- Execution age, wait time per view-state, failed resume count.
- Size of forms/objects explicitly placed in scope by the application.

**JVM/infrastructure perspective**:

- Heap used/committed/max; old generation occupancy, allocation rate, and GC pause frequency/duration.
- Process RSS, container memory limit, CPU, thread count.
- Memory used by remote session store/cache and serialize/deserialize network traffic.
- p95/p99 latency of event resume, timeout rate, and execution load errors.

If there is no direct API to obtain the repository's snapshot count, measure via appropriate instrumentation or incremental snapshot tests followed by heap analysis. **Do not modify Web Flow internals just to read implementation fields** without checking compatibility and measurement overhead.

### 8.2. Reading Heap Dumps Without Double-Counting

Suppose a heap dump shows session A holding an execution with 10 snapshots, each containing a large byte array. Check whether the 10 byte arrays actually exist independently or point to a shared graph. Distinguish:

- **Shallow size**: size of the object itself.
- **Retained size**: amount of memory that would be freed if the object and objects reachable only through it were garbage-collected.
- **Serialized payload size**: byte count when serialized; not equivalent to retained heap size because of object wrappers, buffers, caches, and temporary copies.

If you sum the sizes of every object including both parent and child graphs, you will **double count**. For sizing, prefer the total retained footprint held by repository/session roots and compare scenarios under identical conditions.

## 9. Operating with Multiple Nodes and Distributed Session Stores

When scaling from one node to multiple nodes, active sessions **per node** and the session storage mechanism determine where the load lands:

### 9.1. Local Sessions and Sticky Sessions

If the repository stores executions in a node's HTTP session and the load balancer uses sticky sessions, RAM grows with the sessions actually pinned to that node. Under skewed distribution, a **hot node** may run out of heap first even while the cluster has overall capacity.

Sticky sessions keep a user on the corresponding node, but do not replace a fallback strategy when a node fails. Test what happens when a browser resumes using an old execution URL after switching nodes or losing its session.

### 9.2. Session Replication

If the platform replicates sessions across multiple nodes, an execution/snapshot may occupy capacity in **multiple places**. For instance, a replication factor of 2 can make cluster-wide state storage cost higher than a single-copy model, alongside serialization, network, and synchronization overhead.

Do not mechanically multiply by 2 for every setup: replication may sync full sessions, only deltas, or store data in an external store. Base your math on the actual implementation.

### 9.3. Redis or Out-of-JVM Session Stores

With external session storage, durable state governed by TTL lives in Redis/database and is not necessarily held long-term in node heap. However, each resume may need to transfer the payload over the network, deserialize it, run actions, create a snapshot, and serialize it back.

Additional metrics to monitor include:

- Payload/session size and data transfer bandwidth.
- Hit/miss rates, memory usage, evictions, TTL, and latency of the session store.
- CPU and allocation cost when serializing/deserializing large snapshots.
- Locking behavior and handling of two concurrent events on the same execution.
- Behavior when the cache/session store fails, slows down, or fails over.

The model for a distributed store can be rewritten as:

```text
M_total_cluster_state
  ≈ M_persistent_session_store
    + Σ M_temporary_on_each_app_node
    + M_caches_and_replicas
```

Evaluate both **capacity** and **latency**: reducing node heap by offloading snapshots externally can increase p99 latency if object graphs are too large.

## 10. Diagnosing Memory Growth or GC Pressure

### 10.1. Identifying Problem Patterns

| Observation | Cause to Check | Investigation Action |
| --- | --- | --- |
| Heap grows proportionally with live sessions | Sessions hold many executions or large `flowScope` data | Measure executions/session, retained size from session roots |
| Heap grows as users click Next/Back | Snapshot history accumulating | Measure K before/after events; check repository limits |
| Heap does not drop after flow ends | Executions/sessions not reclaimed, external references, or simply committed heap not returned to OS | Inspect retained objects after an appropriate GC, cleanup state, and session TTL |
| Session store grows fast while node heap is stable | Snapshots stored outside JVM or replication increased | Measure serialized payload, TTL, replication |
| p99 latency rises despite low business CPU | Serialization/GC/repository I/O on the resume path | Profile allocations, GC, and I/O per event |
| Resume fails after Back or on an old tab | Snapshot/execution evicted or session expired | Cross-check keys, TTL, limits, multi-tab behavior |
| Memory spike at confirmation | Many concurrent requests deserializing and creating temporary copies | Load test peak concurrency; observe allocations and live heap |

In particular, distinguish between:

- **Memory leak**: objects no longer needed that remain reachable due to references held beyond the intended lifecycle.
- **Legitimate but excessive load**: sessions/executions/snapshots are still valid and retained by the framework per configuration; addressable via limits or data reduction.
- **High committed heap after GC**: the JVM may keep committed heap for reuse; this does not mean all that memory still contains live objects.

Do not conclude there is a leak solely because RSS or committed heap does not drop immediately after a user finishes a flow.

### 10.2. Recommended Operational Alerts

Set up dashboards/alerts based on measured baselines, such as:

1. Old-generation occupancy and growth rate of live heap after GC.
2. Live sessions, stored executions, and snapshots/execution if metrics exist.
3. GC pause duration, allocation rate, and event timeout/resume error rate.
4. p95/p99 latency of requests entering Web Flow and service processing time.
5. Memory/eviction/latency of the session store if using an external service.

Alert thresholds should derive from actual load capacity and system SLO targets. A threshold such as "80% heap used" is insufficient if the workload has high temporary allocations or GC behaves differently.

## 11. Safe Optimization Workflow

When Web Flow is found to consume significant memory, proceed in order:

1. **Locate**: do heap dumps/metrics show memory held by sessions/repository or by another service/cache? Avoid changing snapshot settings when the root cause lies outside Web Flow.
2. **Measure large objects**: inspect form models, `flowScope`, and `conversationScope`; replace large graphs with IDs, small DTOs, or durable storage where appropriate.
3. **Evaluate snapshot retention**: compare retained snapshot counts against Back/Refresh requirements; test new limits in staging.
4. **Evaluate executions/session**: test multiple tabs, two parallel flows, and old resume URLs when executions are evicted.
5. **Check timeouts**: pick timeouts sufficient for realistic form completion times; provide recovery via drafts when needed.
6. **Re-measure**: run the same workload and compare memory/session, GC rate, p99 latency, resume failure rate, and flow completion rate.
7. **Roll out with observability**: roll out in phases, monitor metrics, and keep a config rollback plan in case Back/Refresh failures or execution losses appear.

Specifically, if the flow calls a service to persist data on the `confirm` event, ensure the business logic tolerates retries/duplicate requests. Reducing snapshots or losing a session may cause users to restart the journey, and the service must prevent creating duplicate orders through appropriate mechanisms.

## 12. Practice Exercises

### Exercise 1 — Calculate Memory

A node has 1,500 sessions, averaging 1.2 executions/session. Each execution retains 8 snapshots with a retained footprint of 20 KiB per snapshot; overhead/execution is 10 KiB and overhead/session is 8 KiB.

Applying the formula:

```text
M = 1,500 × [8 + 1.2 × (10 + 8 × 20)] KiB
  = 1,500 × 212 KiB
  = 318,000 KiB
  ≈ 310.5 MiB
```

**Follow-up question:** if the average snapshot count increases from 8 to 16, how much is memory expected to increase?

**Answer:** incremental increase per execution = `(16 - 8) × 20 = 160 KiB`. Total node increase = `1,500 × 1.2 × 160 = 288,000 KiB ≈ 281.3 MiB`. This is only the model difference and does not account for temporary copies or GC changes.

### Exercise 2 — Identify a Scope Design Flaw

An ordering flow stores 400 detailed `Product` objects in `flowScope` so the review step can display the list. The repository creates multiple snapshots as the customer navigates back and forth. Operations observes memory growing with the number of Back/Next clicks.

State two improvement approaches and their trade-offs:

- **Keep small IDs/DTOs** in the flow and reload needed data at the review step. Reduces snapshot footprint, at the cost of extra reads and needing to handle changing data.
- **Limit snapshot history** after testing Back/Refresh behavior. Reduces memory but may invalidate older continuation URLs.

### Exercise 3 — Investigate a Multi-Node Environment

Two nodes have 4,000 sessions total, but sticky sessions distribute 3,200 sessions to node A and 800 to node B. With the same footprint/session model, which node is at risk of running out of heap first?

**Answer:** node A because session load is imbalanced; you cannot divide by an average of 2,000 sessions/node for capacity planning. You must measure actual distribution and inspect session affinity/failover behavior.

### Exercise 4 — Test Repository Limits

After lowering `max-execution-snapshots`, users report that some old tabs can no longer resume. Build a test case covering: starting a flow, stepping through multiple states, keeping the URL of an old view, returning to that URL, sending an event, and observing the result.

**Acceptance criteria:** the application clearly explains when the execution/snapshot no longer exists, allows restarting or recovering via a verified draft, does not lose already committed business data, and does not create unintended duplicate operations.

## 13. Key Takeaways

- **HTTP sessions, flow executions, and snapshots** have one-to-many relationships depending on configuration; count each separately before estimating.
- You can make a preliminary estimate using `M ≈ S × [B + E × (X + K × D)]` with measurements from the actual application.
- **Snapshot size depends on data in scope and how the repository stores state**. Serialized size, shallow size, and retained heap size are not interchangeable.
- `max-executions` and `max-execution-snapshots` limits can reduce footprint but affect Back/Refresh, multi-tab usage, and resume capability.
- Memory sizing must include the application, GC, temporary copies, session stores, and peak load; testing with a realistic workload is a mandatory validation step.
- When optimizing, prioritize removing large object graphs from flows, choosing lifecycle-appropriate scopes, re-measuring heap/latency, and maintaining safe recovery mechanisms for multi-step journeys.
