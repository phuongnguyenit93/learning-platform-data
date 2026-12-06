# Session Replication or Centralized Session Storage and Data Compatibility Requirements

An ordering flow that runs smoothly on a single JVM is not guaranteed to resume when the next request hits another node. State left on the old node, a snapshot unreadable by the new application version, or two nodes overwriting the same session can all cause users to lose their in-progress journey.

This lesson belongs to the **Performance and Operations** chapter of the **SPRING_WEB_FLOW** module. It focuses on choosing session storage for multi-step journeys, identifying data compatibility requirements, and testing flow continuation across failovers, rolling deployments, or rollbacks.

## 1. Objectives and Concepts to Separate

After this lesson, you will be able to:

- Compare sticky sessions, cross-node session replication, and centralized session stores.
- Distinguish Web Flow snapshot serialization from HTTP session attribute serialization.
- Design scoped DTOs so they can be stored, read, and versioned safely.
- Identify session overwrite risks and local lock limitations.
- Build a cross-version compatibility test matrix.
- Estimate storage, data transfer, and execution restoration costs.

Three distinct questions must be answered:

| Question | Meaning |
| --- | --- |
| Can node B access the state that node A saved? | Data sharing capability and data freshness |
| Can node B read and understand that state? | Format, data class, and flow definition compatibility |
| Can A and B update state without losing changes? | Concurrency coordination and write semantics |

Merely having a shared Redis instance only partially answers the first question. It does not prove the remaining two.

## 2. What Does Web Flow Store in the Session?

With the common mechanism based on [SessionBindingConversationManager](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html), conversations are stored via a session attribute. [ConversationContainer](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/ConversationContainer.html) is the internal container holding those conversations, with a lifecycle tied to the session.

Depending on the repository and snapshot factory, associated state may include:

- Active executions and their snapshot groups.
- Form data in flow scope or view scope kept across requests.
- Conversation-scoped data shared between root flows and subflows.
- Other application or authentication infrastructure attributes in the same HTTP session.

Do not equate the entire HTTP session with a single flow execution. One user may open multiple journeys within the same session; storage capacity and contention risk must account for the total across all those journeys.

Nor is a full copy of the flow definition embedded in every snapshot. The [FlowExecutionStateRestorer API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/support/FlowExecutionStateRestorer.html) shows that restoration also requires the definition and a subflow definition locator. The receiving node must possess the corresponding definitions and resources, not merely raw bytes.

If the project uses a custom repository, check that implementation's storage location and restoration contract before drawing conclusions about sessions.

## 3. Comparing Three Operational Approaches

| Organization | Where Does Primary State Live? | Advantages | What Must Be Solved |
| --- | --- | --- | --- |
| Sticky session, local data | Serving node's heap | Minimal cross-node state transfer on the normal path | Node loss can lose journeys; hard to move active sessions across nodes |
| Session replication | Primary node and one or more replicas per container/solution | Can resume on a replica during failover | Replication latency, payload size, compatibility, and concurrency |
| Centralized session | Shared store like Redis or JDBC via session infrastructure | Nodes can read from the same state source | I/O, serialization, store availability, write policy, and contention |

This is an architectural comparison, not a guarantee that every container replicates synchronously or every centralized store offers identical consistency. You must know when a change is considered durably saved and where other nodes read from.

Sticky sessions can be combined with replication or a centralized store to reduce node switching. They do not replace failover testing and do not turn Java locks into distributed locks.

### Processing Flow with Centralized Sessions

```mermaid
flowchart LR
    C[Browser and session cookie] --> LB[Load balancer]
    LB --> A[Node A]
    LB --> B[Node B]
    A --> S[Shared HTTP session store]
    B --> S
    A --> D[Business data store]
    B --> D
```

The session store serves conversation continuation. The business store serves orders, payments, and durable drafts. Both roles may use similar technology, yet their lifecycles and data contracts differ.

## 4. Two Serialization Layers May Exist

This is easily overlooked when moving from a single node to centralized sessions:

```text
DTO in scope
    ↓ serialization by snapshot factory, if configured
Web Flow snapshot
    ↓ inside conversation/session structure
HTTP session attribute
    ↓ serializer of replication mechanism or session repository
Bytes stored in replica or centralized store
```

[SerializedFlowExecutionSnapshotFactory](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html) creates snapshots via Java serialization with optional compression. Meanwhile, the HTTP session infrastructure has its own serializer for the attributes it stores.

Practical consequences:

- Switching the session serializer to JSON does not automatically change the byte format inside a Web Flow snapshot.
- A standalone DTO converting to JSON does not prove the conversation container, snapshots, and authentication attributes can all serialize.
- A snapshot serializing successfully does not prove the session storage layer wrote that data successfully.
- Node B must be able to read both the outer session structure and the inner flow state.

[Spring Session's Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html) document customizing session serializers and using namespaces to isolate data. When swapping serializers, test the full actual attribute graph, including framework-internal types—not just a single application DTO.

Changing serializers or compression formats alters the stored data contract. Nodes sharing data must have compatible read policies, migration paths, or clear session domain isolation.

## 5. Designing Scoped Data for Cross-Node Portability

| Keep in Conversation State | Reload or Manage Outside Scope |
| --- | --- |
| Draft IDs, cart IDs, user selections | Connections, streams, threads, executors |
| Form DTOs with small, explicit object graphs | Service beans, repository beans, open resources |
| Text, numeric, and timestamp values per contract | Request/response objects or single-call context |
| Lists of IDs or essential summaries | Large entity graphs, uncontrolled proxies/lazy associations |

With Java serialization, `implements Serializable` on the root object is insufficient if the graph contains any non-serializable object. The [Serializable API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html) documents graph traversal and failing upon encountering non-serializable objects.

Keeping IDs and reloading data reduces snapshot size, but you must decide which data should reflect the current moment and which must remain fixed to the snapshot the user confirmed. For example, reloading the latest product price can alter a quote; this is a business decision, not just a space optimization.

### Illustrative DTO

```java
package example.checkout;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CheckoutDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private int schemaVersion = 1;
    private String draftId;
    private String recipientName;
    private List<String> selectedItemIds = new ArrayList<String>();

    public int getSchemaVersion() {
        return schemaVersion;
    }

    public String getDraftId() {
        return draftId;
    }

    public void setDraftId(String draftId) {
        this.draftId = draftId;
    }

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }

    public List<String> getSelectedItemIds() {
        return selectedItemIds;
    }

    public void setSelectedItemIds(List<String> selectedItemIds) {
        this.selectedItemIds = new ArrayList<String>(selectedItemIds);
    }
}
```

This DTO illustrates compact data holding no services or connections. It remains mutable for form binding, so it is not automatically safe if shared concurrently. The setter also assumes a non-null input list; validation and normalization rules must be defined in the real application.

`schemaVersion` expresses structural versioning per application convention. It does not automatically upgrade snapshots and does not replace versioning of the overall flow/runtime.

## 6. Data Compatibility Is More Than Keeping `serialVersionUID`

Separate at least three compatibility layers:

| Layer | Question to Answer |
| --- | --- |
| Format and types | Can the new node read bytes written by the old node? |
| Data semantics | Do the read values still satisfy business rules? |
| Flow behavior | Do states, events, subflows, and expressions still match the saved data? |

`serialVersionUID` is one piece of Java serialization compatibility. Keeping the same UID does not guarantee data semantics haven't changed, and changing the UID is not a migration strategy.

Examples of changes requiring analysis:

- Adding an optional field: legacy data may lack values that new code expects.
- Changing an amount field's representation or unit: bytes deserialize cleanly, yet semantics break.
- Renaming packages or changing field types: can make reading incompatible.
- Adding an enum value unknown to the older version: rollback paths must be tested separately.

The [Java Serialization Specification, Versioning section](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/version.html) outlines the responsibility to preserve contracts across versions and distinguishes compatible from incompatible changes. Deserializing an object is not enough to conclude an active journey will execute properly.

### New Fields and Default Values

Suppose a new release adds `deliveryMethod` and wants a default of `STANDARD`. Never assume a field initializer will always run to populate values for old Java-serialized data. You need an explicit normalization step or compatible read logic.

Example normalization logic per application contract:

```java
public String resolveDeliveryMethod(String storedValue) {
    return storedValue == null ? "STANDARD" : storedValue;
}
```

This rule holds only if `STANDARD` is truly valid semantics for legacy data. For currency or payment status, guessing a default value can cause business errors; you need explicit data sources and conversion rules.

Changing `schemaVersion` also requires rules for reading legacy records. If a version field did not exist in historical data, the reader must handle its absence according to the chosen contract instead of blindly treating arbitrary values as valid.

## 7. Flow Definitions and Dependencies Must Also Be Compatible

A snapshot may capture state paused at `reviewOrder`, yet the new release renamed or removed that state. A readable DTO is not enough for the execution to continue.

Changes to include in deployment reviews:

- Changing flow IDs or definition registration paths in the registry.
- Renaming a state where executions are currently paused.
- Changing subflow IDs, inputs/outputs, or subflow outcomes.
- Renaming scoped variables referenced by expressions in later steps.
- Changing services, converters, or validators needed when resuming the flow.
- Upgrading Spring Web Flow / Spring Framework dependencies affecting data structures or restoration mechanisms.

These items are compatibility boundaries to test, not a claim that every change breaks every snapshot. Impact depends on execution paths and the implementation in use.

One risk-reduction technique is keeping old definitions for in-flight executions while routing new journeys to versioned definitions via application routing. Even then, you must preserve compatibility of the session container, serializers, and shared dependencies; renaming a flow alone does not isolate every data layer.

When compatibility cannot be maintained, the product must decide whether users resume from a durable draft or restart with a clear notice. Never treat internal framework snapshots as a long-term storage format capable of auto-upgrading across arbitrary versions.

## 8. Re-Reading the Same Object and Session Dirty Tracking

In a single JVM using local sessions, mutating a nested object in the session can be immediately visible on the next request because the same in-memory object is reused. Out-of-JVM session stores typically follow a read–modify–write cycle with their own change-detection mechanisms.

General example:

```java
CheckoutDraft draft = (CheckoutDraft) session.getAttribute("checkoutDraft");
draft.setRecipientName("An Nguyen");
```

This snippet only mutates the object. Whether the change gets persisted depends on the session mechanism and how dirty tracking is integrated.

For attributes **managed directly by the application**, an explicit update might look like:

```java
CheckoutDraft draft = (CheckoutDraft) session.getAttribute("checkoutDraft");
draft.setRecipientName("An Nguyen");
session.setAttribute("checkoutDraft", draft);
```

Do not apply this blindly by manually mutating or re-setting Web Flow's internal containers. For data in flow scope, inspect Web Flow's save path alongside the actual session repository, and use supported extension APIs if customization is needed.

### `SaveMode` and `FlushMode` Are Two Different Things

The [SaveMode API](https://docs.spring.io/spring-session/reference/3.5/api/java/org/springframework/session/SaveMode.html) describes how attributes needing persistence are tracked: on set calls, also attributes that were retrieved via get, or saving all attributes. The [FlushMode API](https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/FlushMode.html) describes when writes occur, such as on save or as early as possible.

Corresponding test questions:

```text
Was the change marked to be saved?
        ↓
When does the actual save operation happen?
        ↓
Can another node read the updated value afterward?
```

Enabling immediate flush does not automatically detect nested object mutations. Saving all attributes unconditionally can also increase overwrites under concurrent requests; never treat it as a universal fix without testing.

## 9. Centralized Session Config Examples Need Context

An illustrative Spring Session Redis configuration using annotations:

```java
package example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession(
        redisNamespace = "learning:swf:sessions",
        maxInactiveIntervalInSeconds = 1800,
        flushMode = FlushMode.ON_SAVE,
        saveMode = SaveMode.ON_SET_ATTRIBUTE)
public class HttpSessionConfig {
}
```

This is not a complete configuration. The application also needs dependencies, a Redis connection factory, and appropriate filter wiring. If the project already uses auto-configuration, pick one consistent configuration path rather than stacking multiple session repositories.

Annotation attributes are documented in the [EnableRedisIndexedHttpSession API](https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/data/redis/config/annotation/web/http/EnableRedisIndexedHttpSession.html). The values above merely show where settings live—they do not prove that a specific project's combination of save mode and Web Flow works properly.

All nodes sharing sessions must agree on the store, namespace, serializer, and access configurations. Sharing cookies across different namespaces makes requests hitting a new node look like lost sessions. Conversely, sharing a namespace between two mutually unreadable versions causes deserialization failures or corrupted mutations.

Changing namespaces per version only isolates data according to a routing plan; users must also be routed to the matching version group. Without that routing, users will repeatedly land on fresh sessions whenever switching nodes.

## 10. Centralized Sessions Do Not Provide Distributed Flow Locks

Suppose two requests for the same session hit A and B:

```text
A reads the session at data version X.
B reads the session at data version X.
A updates execution 1 and saves the session.
B updates execution 2 from its stale copy, then saves the shared attribute.
```

Depending on storage structure and write policies, A's update may be overwritten even though both requests acted on two separate executions. Writing per attribute reduces update blast radius, yet a single attribute holding the entire conversation container remains a single unit of contention.

[JdkConcurrentConversationLock](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/JdkConcurrentConversationLock.html) is backed by `ReentrantLock`. From that mechanism, you cannot infer that two object copies read independently in two JVMs share a distributed lock.

Define coordination strategies based on your real system, such as:

- Routing active requests of a session to the same owner node, paired with a clear failover policy.
- Using a repository or concurrency mechanism designed for cross-node state sharing.
- Applying version checks/locks at the specific data unit requiring protection.

When using leases or distributed locks, also account for lease expiration mid-processing, stale-owner writes, and dead processes. Adding a naive Redis lock does not automatically guarantee all requests are coordinated safely.

Specifically, payments or order creation require business-layer constraints and idempotency. Session locks never replace those guarantees.

## 11. Rolling Deployments and Rollbacks Require Bidirectional Compatibility

During a rolling deployment, A may run the old build while B runs the new build. A single session can be written by both.

| Writer | Reader | Test Objective |
| --- | --- | --- |
| V1 | V1 | Baseline behavior of the running version |
| V1 | V2 | New version reads and resumes legacy data |
| V2 | V2 | New version handles data it produced itself |
| V2 | V1 | Data written by new version remains usable if rolling back to old version |

Testing only V1 → V2 is insufficient for rollbacks. Once V2 writes a new enum constant, alters field meaning, or updates snapshot structure, V1 may fail to continue.

Strategies to evaluate:

| Strategy | When Appropriate | Accompanying Conditions |
| --- | --- | --- |
| Shared sessions with bidirectional compatibility | Need to shift requests across versions during rollout | Prove the read–write matrix and flow contracts |
| Pin old sessions to V1 group, new sessions to V2 | Want to drain legacy journeys before shutting down old nodes | Routing, drain window, and handling old-node failures |
| Separate namespaces / version groups | Formats cannot be shared | Route entire session lifecycle and handle transition UX |
| Proactively terminate old flow sessions and restart | Resuming legacy state is unsupported | Clear notice, preserve needed business results and drafts |

Draining HTTP connections is not enough: flows can pause for minutes between requests. Drain policies must account for incomplete journeys, not merely in-flight HTTP requests at an instant.

Rolling back binaries is also insufficient if session data has already transitioned into a format old binaries cannot read. Decide upfront whether data can be rolled back or must recover via an alternate business path.

## 12. Properly Testing Failover

A test that only hits `/health` on node B does not prove B can resume an execution created on A. The scenario must preserve the same session context and advance through saved state.

```text
1. Run A and B with the exact store/session configuration under test.
2. Force the client to launch the flow on A.
3. Advance to review, save form data, and pause at a view-state.
4. Confirm changes are persisted per the infrastructure contract.
5. Route the next request to B, preserving client cookies and keys.
6. Submit a valid event from the open screen.
7. Verify state, form data, validation, and final output.
8. Confirm zero unintended duplicate business side effects.
```

Include evidence that the second request actually landed on B, such as a node identifier in test telemetry. Arbitrarily hitting direct URLs on different hostnames can prevent cookies from being sent and turn a failover test into a new-session test.

Separate failure timing scenarios:

- A stops after state was saved and the response reached the client.
- A stops mid-request before saving the new state.
- A committed business writes but failed to finish saving the session or sending the response.

These three cases differ in data loss and retry characteristics. The session store and business transaction do not automatically participate in one atomic transaction.

With asynchronous replication, a replica may lack the latest snapshot upon failover. Recovery contracts must align with the consistency guarantees of the chosen mechanism; simply seeing "a replica exists" is not enough.

## 13. Testing Compatibility Across Two Builds

A test serializing and deserializing a DTO on the same classpath mainly verifies that the current object graph can be saved. It does not test data produced by a previous build.

A better workflow:

```text
Build V1 generates fixture data using the real serializer/snapshot config.
        ↓
Build V2 reads the fixture, validates data, and resumes the flow.
        ↓
V2 processes a step and writes state back out.
        ↓
V1 reads the data written by V2, if rollback is required.
```

Do not load two versions of identically named classes onto the same classpath and assume you tested two independent versions. Use two separate processes or containers with their respective artifacts and test infrastructure controlling exchanged payloads.

Fixtures should cover critical pause points:

- Forms with missing fields or validation errors.
- View-states containing fully bound DTOs.
- Parent flows currently inside a subflow with conversation-scoped data.
- The step immediately preceding the final write action.
- Multiple executions in the same session.
- History snapshots if the product permits Back navigation.

Verify data, behavior, and business outcomes. Asserting solely "throws no exception on read" can miss new fields holding invalid values or flows routing to unexpected states.

When upgrading framework versions, testing with real snapshots and sessions from the old version is mandatory if preserving active sessions is a goal. DTO-only tests do not cover framework-internal classes.

## 14. Estimating Session Storage and Transfer Costs

An approximate model for logical payload size:

```text
M ≈ S × [B + E × N × P]

S: retained sessions
B: baseline data and non-snapshot conversation parts per session
E: average executions per session
N: average retained snapshots per execution
P: average serialized size per snapshot
```

This model is intentionally simplified, omitting full store metadata, indexes, heap objects, buffers, compression, and replicas. Do not multiply `conversationScope` into every snapshot by assumption if the actual implementation stores it separately.

Illustrative assumption:

```text
S = 12,000 sessions
B = 8 KiB
E = 2 executions/session
N = 6 snapshots/execution
P = 24 KiB/snapshot

M ≈ 12,000 × (8 + 2 × 6 × 24) KiB
  = 3,552,000 KiB
  ≈ 3.39 GiB logical payload
```

With three total copies of this payload stored, payloads alone total roughly 10.16 GiB before overhead. This is an illustrative calculation from assumptions, not a Spring Web Flow benchmark.

Write bandwidth also depends on the unit of update. If every write re-persists an attribute holding a large container, changed payload bytes can vastly exceed the single form field edited. Session-attribute-level deltas do not necessarily equal field-level deltas within a DTO or individual snapshot.

Metrics to collect:

| Metric | Used to Decide |
| --- | --- |
| Session and snapshot sizes at p50/p95/p99 | Which forms or journeys bloat state |
| Serialization/deserialization duration | CPU cost during pause and resume |
| Session store read/write latency | I/O contribution to response times |
| Write frequency and transferred bytes | Network and state-store pressure |
| Retained executions/snapshots | Limits and history policies |
| Recovery error rate by node/app build | Failover and deployment compatibility |

Measure journeys with large payloads and multiple tabs too. Low averages can hide a cohort of huge sessions causing tail latency or memory pressure.

## 15. Optimizing Based on Measured Causes

| Observation | Improvement Path to Verify |
| --- | --- |
| Large snapshots from entity lists | Store IDs/summaries, paginate, or reload per data contract |
| Many unnecessary snapshots | Tune limits and history around desired Back experience |
| CPU-heavy serialization | Shrink object graphs, benchmark compression settings and snapshot frequency |
| High session I/O | Inspect update units, save/flush modes, and unnecessary session accesses |
| Updates lost on node switch | Check change persistence, concurrency coordination, and write units |
| New deploy breaks restoration | Inspect data classes, serializers, definitions, and dependencies |

Compression reduces stored/transferred bytes at the cost of CPU; there is no universal optimal setting for all flows. Reducing snapshot counts can limit history navigation, so pair it with behavioral tests.

Increasing timeouts does not fix deserialization errors, enlarging connection pools does not shrink session sizes, and adding sticky sessions does not prove failover correctness. Tie every change to measured evidence.

## 16. When the Session Store Is Unavailable or Data Is Lost

Distinguish at least three operational states:

- The session genuinely expired or the execution was evicted per lifecycle.
- The session store is temporarily unreachable.
- Data exists but cannot be read due to incompatibility.

Do not lump all three into "session expired" in telemetry. Users may receive a simple recovery UX, but operations needs to preserve the true technical root cause.

Never silently route the request to a fresh local session and replay an old confirmation action. Doing so can spawn a duplicate journey and break traceability of executed commands.

When a flow cannot be restored, first reconcile business outcomes using a stable request ID. If an order was already created, direct the user to the saved result; if a durable draft exists, start a fresh execution from that draft per product policy.

Even a replicated or backed-up session store should never be the sole home for confirmed orders. Sessions have TTLs and can be reclaimed per lifecycle; business records require their own durable persistence contract.

## 17. Practice Exercise and Completion Criteria

For a flow with forms, validation, and subflows:

1. Diagram where your system stores sessions, conversations, snapshots, and business drafts.
2. List the serializer at every layer and dependency versions on each node.
3. Measure state size across three steps carrying different amounts of data.
4. Execute A → B after saving a form and confirm data is preserved accurately.
5. Run two concurrent requests for the same session across two nodes and check for lost updates.
6. Test V1 → V2 and V2 → V1 if rollback support is required.
7. Simulate temporary session store unavailability and verify recovery creates no duplicate commands.

Complete when you have verified evidence of journey resumption, data compatibility, concurrency behavior, and business outcomes—not merely evidence that Redis holds a session key.

## 18. Self-Check Questions

**Does using Redis allow any node to resume flows immediately?**

No. State must be persisted properly, serializers and definitions must be compatible, and appropriate concurrency coordination must be in place.

**Does changing the session serializer to JSON eliminate Java serialization of snapshots?**

Not automatically. The snapshot factory and the session serializer can be two independent layers.

**Is keeping `serialVersionUID` unchanged enough for rolling deployments?**

No. Data semantics, states/subflows, dependencies, and backward writes from the new build to the old build also matter.

**What does a DTO round-trip test within the same JVM prove?**

It checks part of the data graph under current configuration. It does not prove compatibility between two builds or real execution resumption on another node.

**Why can two distinct executions still cause lost session updates?**

If both mutate a shared container attribute using independent read–modify–write cycles, the later write can overwrite changes made by the other request.

## 19. References

- [SessionBindingConversationManager](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html): session-bound conversations.
- [SerializedFlowExecutionSnapshotFactory](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshotFactory.html): Java serialization and snapshot compression.
- [FlowExecutionStateRestorer](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/support/FlowExecutionStateRestorer.html): data and definitions needed during restoration.
- [Spring Session — Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html): session serializers and namespaces.
- [Spring Session — API Documentation](https://docs.spring.io/spring-session/reference/api.html): session repository responsibilities.
- [Java Serialization Specification — Versioning](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/version.html): serialized data compatibility across versions.

Examples are educational content and have not been executed against your repository. Links to `current` and unpinned docs may change; verify against the exact versions of Spring Web Flow, Spring Session, Servlet API, and JDK in use before applying configurations.
