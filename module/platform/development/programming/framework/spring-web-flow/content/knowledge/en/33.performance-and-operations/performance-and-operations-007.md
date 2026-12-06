# HTTP Sessions, Load Balancing, and Session Affinity Choices

## 1. Why Must Web Flow Be Accounted For in Multi-Node Deployments?

Spring Web Flow (SWF) preserves the context of a journey across multiple HTTP requests. For example, a user starts booking a room on node A, enters details, waits a few minutes, and sends the next event. The subsequent request might be routed by the load balancer to node B.

For node B to resume the exact journey, the system must locate the **flow execution** started by the browser. In the default configuration, Web Flow uses a conversation manager that stores conversations inside the HTTP session. Consequently, how the application stores sessions and how the load balancer routes requests directly affect the ability to resume a flow.

A single-server deployment usually hides these issues. When adding instances for scale or fault tolerance, you must answer:

- Does the flow execution live in node memory or a shared store?
- Can the next request hit a different node?
- If the node holding the session stops, can the user continue?
- Is data in flow scope serializable for replication/storage?
- Can two concurrent requests update the same execution from two nodes?
- When the session expires, how are the flow and draft data handled?

**Learning objective:** understand the relationship between HTTP sessions, the flow execution repository, and the load balancer; choose among session affinity, session replication, or a shared session store; configure execution/snapshot limits; and test behavior during node switching, node loss, or session expiration.

## 2. Distinguishing HTTP Session, Flow Execution, and Execution Repository

These three concepts are related but not synonymous:

| Component | Role | Example |
| --- | --- | --- |
| HTTP session | Server-side session tied to a session ID sent via browser cookie | Login state, session attributes, shared session data |
| Flow execution | A specific running instance of a flow definition, with current state and scoped data | Booking wizard currently in state `review` |
| Flow execution repository | Mechanism to store, restore, and remove paused flow executions | Looking up an execution key to resume a flow |

When a flow enters a `view-state`, it pauses and waits for the next event. When the browser sends a request with an execution key, `FlowExecutor` resumes the corresponding execution. The repository is responsible for locating and restoring that state.

```mermaid
sequenceDiagram
    participant B as Browser
    participant LB as Load balancer
    participant N1 as Node A
    participant N2 as Node B
    participant R as Flow execution repository
    participant S as HTTP session store

    B->>LB: Flow launch request
    LB->>N1: Select node A
    N1->>R: Create flow execution
    R->>S: Save conversation in session
    N1-->>B: View + execution URL
    B->>LB: Next request + session cookie + execution key
    LB->>N2: Select node B
    N2->>R: Resume execution
    R->>S: Look up conversation in session
    S-->>R: Return flow state
    R-->>N2: Restored flow execution
    N2-->>B: Next view
```

The diagram depicts both nodes accessing a shared session store. If sessions live solely in node A's RAM, node B cannot restore the conversation from the execution key alone.

### 2.1. Where Does the Default Repository Store Data?

In Spring Web Flow's default configuration, `SessionBindingConversationManager` stores conversations in the session attribute map. The repository uses the conversation manager to manage executions bound to that conversation.

This means:

- The session cookie helps the server locate the right HTTP session.
- The conversation manager locates the corresponding conversation inside that session.
- The flow execution repository locates the execution/snapshot by execution key.
- The flow executor restores the execution and processes the event.

`FlowExecutionRepository` is an abstraction. Applications can swap out the conversation manager or provide custom repository/storage implementations. Therefore, never assume every Web Flow setup stores executions in the same store; verify the actual implementation in use.

### 2.2. An Execution Key Is Not a Session ID

A flow URL may contain an execution parameter, for example:

```text
/booking?execution=e1s2
```

`e1s2` is purely illustrative. It identifies the execution or snapshot that Web Flow needs to resume. The session cookie identifies the HTTP session. The two values serve different purposes.

An execution key is not:

- Proof that the user is authenticated.
- A booking ID or business record ID.
- Authorization to access business data.
- A token meant for indefinite bookmarking.

Services must still authenticate and verify data ownership on every sensitive operation. Never treat a valid execution key on a request as sufficient permission to view or edit a record.

## 3. What Is Session Affinity (Sticky Sessions)?

**Session affinity**, also known as **sticky sessions**, configures the load balancer so subsequent requests from the same browser session are routed to the same application node while that node remains healthy.

Example:

```text
Browser A
   |
   | session cookie
   v
Load balancer
   |
   +---- request 1 ----> Node A
   +---- request 2 ----> Node A
   +---- request 3 ----> Node A

Browser B
   |
   v
Load balancer
   |
   +---- request 1 ----> Node B
   +---- request 2 ----> Node B
```

If HTTP sessions and conversations exist only in node A's memory, pinning Browser A's requests to node A lets Web Flow find the flow execution.

Load balancers typically maintain affinity via a cookie generated by the load balancer or application server. Some setups use IP addresses, but IP affinity breaks easily when users switch networks, use proxies, or sit behind NAT. Cookie-based affinity generally identifies sessions more reliably.

### 3.1. What Do Sticky Sessions Solve?

Sticky sessions are helpful when:

- The application stores `HttpSession` in each node's RAM.
- Flow executions are stored via the default session-bound conversation manager.
- Neither session replication nor a shared session store is configured.
- You want to prevent the next request from hitting a node that lacks the user's session.

Sticky sessions eliminate the need to move sessions between nodes during normal requests. They also let requests in the same session reuse node-local caches.

### 3.2. Sticky Sessions Do Not Provide Failover

If node A stops, sessions in A's RAM are lost. The load balancer can route the next request to node B, but B has none of the old flow execution data.

| Scenario | Sticky Sessions + RAM Sessions Only |
| --- | --- |
| Next request while node A is healthy | Usually resumes normally |
| Node A restarts | Existing sessions may be lost |
| Node A is removed from cluster | Requests move to another node, but old flows cannot be restored |
| Scaling out additional nodes | Affinity config needed to avoid hitting nodes without the session |
| Maintenance on a node serving active users | May interrupt active running flows |

**Affinity keeps requests on the node holding the session; it does not back up sessions or recover data when a node fails.**

## 4. Three Ways to Store Sessions Across Multiple Nodes

There are three common models. You can combine session affinity with replication or a shared store to get both locality and failover capability.

### 4.1. Node-Local In-Memory Sessions

```text
Node A: RAM
  └── HttpSession A
       └── Flow conversations

Node B: RAM
  └── HttpSession B
       └── Flow conversations
```

The load balancer must maintain affinity so a session's requests return to the same node.

**Pros**

- Simple configuration.
- No external session store access per request.
- Low session read/write latency.

**Limitations**

- Node failure can wipe out sessions and flow executions.
- Scaling in or deploying nodes must account for active users.
- Requests cannot be routed arbitrarily to other nodes.
- Session data does not automatically sync across nodes.

This model fits development environments, small single-node applications, or systems where forcing users to restart journeys upon node loss is acceptable.

### 4.2. Application Server Session Replication

Some servlet containers/application servers support replicating HTTP sessions across nodes:

```text
Node A <------ replication ------> Node B
   |                                  |
   +--------- shared session ---------+
```

Once a session replicates successfully, node B can restore it if the load balancer routes a request to B.

Keep in mind:

- Session attributes must satisfy the container's serialization requirements.
- Replication may be synchronous or asynchronous depending on the product.
- Replication adds network traffic and serialization/deserialization overhead.
- With async replication, the latest updates may not have reached the standby node when the source node dies.
- All nodes must have compatible classes to deserialize the data.

Replication improves continuity after node failures, but requires testing with your exact container, version, and replication mode. Never assume enabling clustering automatically makes every flow execution safe.

### 4.3. Shared Session Store with Spring Session

Spring Session replaces the `HttpSession` implementation with one backed by a shared repository, such as Redis or JDBC.

```text
             +----------------+
Browser ---->| Load balancer  |
             +-------+--------+
                     |
             +-------+-------+
             |               |
          Node A           Node B
             |               |
             +-------+-------+
                     |
             +-------v-------+
             | Spring Session|
             | Redis / JDBC  |
             +---------------+
```

Every node reads and writes the same session by session ID. If a request shifts from node A to B, node B fetches the session from the shared store instead of looking in A's RAM.

**Pros**

- No strict dependency on a single node to read sessions.
- Easier scale-out and scale-in.
- Sessions can survive an application node restart, provided the session store stays healthy and the session has not expired.
- Independent of container-specific replication mechanisms.

**Costs and Prerequisites**

- Every request touching the session may incur I/O to Redis/JDBC.
- Sessions must serialize/deserialize cleanly with the configured serializer.
- The session store needs HA, monitoring, backups, and TTL management.
- Redis/JDBC becomes a critical dependency for every session-dependent request.
- A shared store does not automatically share local caches, in-RAM singleton state, or uncommitted business data.

Spring Session integrates transparently with `HttpSession`; applications continue using Web Flow with standard session abstractions. In Web Flow's default setup, conversations live in the session, so a shared session store lets all nodes access the same conversations.

## 5. Comparing Sticky Sessions, Replication, and Shared Stores

| Criterion | Sticky + Local RAM | Container Replication | Spring Session Redis/JDBC |
| --- | --- | --- | --- |
| Can requests hit any node? | No, if session must be preserved | Yes, after replication completes | Yes, if all nodes share the same repository |
| Single-node fault tolerance | Low | Depends on replication | Better if the store stays healthy |
| Session latency | Low | Replication overhead | Store access overhead |
| Serialization | May not be needed if session never leaves node | Required per container rules | Required per serializer/repository |
| Scale out/in | Must manage affinity and sessions on drained nodes | Cluster-dependent | More flexible |
| Operations | Simple | Application-server dependent | Must operate Redis/JDBC |
| Best suited for | Single node or systems tolerating session loss | Clusters on containers supporting replication | Multi-instance apps needing shared sessions |

### 5.1. Should Sticky Sessions Still Be Enabled When Using Redis?

Often yes. A shared session store lets requests hit any node, while sticky sessions can still help by:

- Leveraging local caches.
- Reducing node switching between consecutive requests.
- Reducing cases where concurrent requests in the same session hit different nodes.

Here, affinity is a routing optimization rather than the sole requirement for reading sessions. If the serving node fails, the load balancer must be able to drop stale affinity and route requests to a healthy node.

Never rely on sticky sessions to mask a misconfigured shared store. Explicitly test resuming requests on a different node.

## 6. Configuring Execution and History Snapshot Limits

A single user can open multiple flow executions in the same HTTP session: multiple tabs, multiple bookings, or multiple wizards. Each execution can hold state and history snapshots. Without limits, sessions can grow large and exhaust memory or session store capacity.

Spring Web Flow lets you cap execution and snapshot counts:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="30" />
</webflow:flow-executor>
```

Meaning:

- `max-executions`: maximum flow executions per user session across all flow definitions. When exceeded, the oldest execution is evicted.
- `max-execution-snapshots`: maximum history snapshots per flow execution.

### 6.1. Choosing `max-executions`

If set too low:

- Users opening multiple tabs may cause older executions to be evicted.
- An open tab ends up with an invalidated execution key.
- Returning to an older tab forces the user to restart the flow.

If set too high:

- A session may retain many abandoned executions.
- Session size grows.
- Serialization, replication, or Redis/JDBC write costs increase.

Measure how many concurrent wizards users actually open. If the app has only one short flow, a small limit makes sense. If users work on multiple records in parallel, pick a limit matching that behavior.

### 6.2. Choosing `max-execution-snapshots`

History snapshots support browser Back by restoring prior states.

| Value | Meaning |
| --- | --- |
| `0` | Disables snapshot history |
| Positive integer, e.g. `30` | Keeps at most that many snapshots per execution |
| `-1` | Unlimited snapshots |

With `0`, browser Back may submit an execution key pointing to an unsaved snapshot and fail to restore state as expected. With `-1`, sessions can bloat in flows with many steps/events.

Base limits on Back/Refresh needs and measured sizes. Never enable unlimited snapshots just to avoid designing a retention policy.

### 6.3. `max-executions` vs. `maxConversations`

`SessionBindingConversationManager` also has a `maxConversations` property limiting concurrent conversations in a session. The default is 5; when exceeded, the oldest conversation ends.

The two limits operate at different layers:

- `max-executions` caps flow executions via repository/executor configuration.
- `maxConversations` caps conversations managed by the conversation manager.

When tuning both, ensure they do not make multi-tab behavior unpredictable. If an application defines multiple flow executors in the same web app, each session-binding conversation manager needs a distinct `sessionKey` to avoid session attribute collisions.

## 7. Configuring Spring Session with Redis

Spring Session provides an `HttpSession` backed by Redis. The following configuration illustrates enabling Redis sessions in a Servlet application:

```java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "myapp:spring-session"
)
public class HttpSessionConfig {

    // Provide a RedisConnectionFactory from infrastructure config.
    // Configure endpoint, authentication, TLS, timeouts, and pool
    // according to the deployment environment.
}
```

In non-Spring-Boot Servlet apps, register `springSessionRepositoryFilter` for all requests before any filter or component that accesses `HttpSession`. You can use `AbstractHttpSessionApplicationInitializer`:

```java
public class SessionInitializer
        extends AbstractHttpSessionApplicationInitializer {

    public SessionInitializer() {
        super(HttpSessionConfig.class);
    }
}
```

With Spring Boot, the Spring Session Redis dependency and auto-configuration register the corresponding filter automatically. Verify exact dependency coordinates and configuration properties against your Spring Boot/Spring Session versions.

### 7.1. The Filter Must Run in the Right Order

Spring Session replaces `HttpSession` via the `springSessionRepositoryFilter` servlet filter. This filter must run before any filters or components that read/write the session, including Spring Security integration.

If the filter runs too late, an earlier component may create or access the container-native session before Spring Session wraps it. In that case, different parts of the same request use incompatible session implementations.

Checklist:

- Filter is mapped to all URLs requiring sessions.
- Filter runs before Spring Security and other session-accessing filters.
- No duplicate configuration creates a conflicting session repository in the same app.
- All nodes use the same Redis namespace and serializer configuration.

### 7.2. Spring Session Does Not Change How Flows Use Scopes

Flow definitions continue using scopes normally:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingDraft"
         class="com.example.booking.BookingDraft" />

    <view-state id="editBooking" view="booking/edit">
        <transition on="continue" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

The flow executor and conversation manager continue interacting with the `HttpSession` abstraction. Spring Session handles persisting session attributes to Redis. You do not need to rewrite flow variables against Redis APIs.

### 7.3. Choosing Between Redis and JDBC

| Criterion | Redis | JDBC |
| --- | --- | --- |
| Characteristics | In-memory key-value store, fast access | Stores sessions in relational tables |
| Best suited for | High read/write session frequency needing low latency | Existing DB infrastructure, preference for DB-managed sessions |
| Resources to monitor | Memory, eviction, replication, latency, connections | Connection pool, indexes, locks, query latency, table growth |
| Expiration | Redis repository TTL/expiration | Repository cleanup/expiration and scheduled jobs |
| Operational risks | Redis unavailability or accidental eviction of active sessions | Large session tables; queries/cleanup adding DB load |

Choose based on workload characteristics and operational capability. Redis is not automatically superior for every system; likewise, JDBC should not share a transactional business database without measuring load and connection limits.

## 8. Serialization and Designing Data in Flow Scopes

When using session replication or Spring Session with serializers, session data must be saveable and restorable. With Web Flow's default scope implementations, objects in `flowScope`, `viewScope`, and `flashScope` must satisfy serializability requirements. `conversationScope` is stored in the HTTP session and should also be serializable for replication.

### 8.1. What Should Be Stored in Scopes?

Prefer:

- Booking/record IDs.
- Small DTOs containing only fields needed across steps.
- Search criteria, filters, current page.
- Lightweight selection results reloadable from a service.
- Status values needed to drive flow routing.

Example:

```java
public class BookingDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long bookingId;
    private LocalDate checkIn;
    private LocalDate checkOut;
    private int guestCount;

    // getters and setters
}
```

Storing `bookingId` and form-essential fields is far easier to serialize, version, and store compactly than a large entity graph.

### 8.2. Avoid Storing Unsuitable Objects

Do not keep in flows/sessions:

- `HttpServletRequest`, `HttpServletResponse`, `InputStream`, or open streams.
- Large uploaded file byte arrays.
- Hibernate `Session`, JPA `EntityManager`, or connections not designed for serialization.
- Entity graphs with complex lazy associations.
- Objects holding threads, executors, sockets, or OS resources.
- Large data caches that can be reloaded from a database/service.

A single non-serializable object can cause session save failures or break resuming after switching nodes.

### 8.3. Never Put Full Query Results into `flowScope`

Poor pattern:

```xml
<on-render>
    <evaluate expression="hotelService.findAllHotels()"
              result="flowScope.allHotels" />
</on-render>
```

If the list holds tens of thousands of hotels, every session retains a huge copy. With many concurrent sessions, RAM/Redis consumption climbs rapidly.

Instead, keep criteria and current page, and query paginated results:

```xml
<on-render>
    <evaluate expression="hotelService.search(criteria, pageRequest)"
              result="viewScope.hotelPage" />
</on-render>
```

Store only data essential for the journey. Large result sets should be paginated or cached in a dedicated layer.

### 8.4. Serializers and Rolling Deployments

When deploying a new version while users still have active old flow executions, the session store may hold objects serialized by the previous version's classes.

If a class changes structure incompatibly, new nodes may fail to deserialize old sessions. Mitigate risk by:

- Keeping session DTOs small and structurally stable.
- Managing `serialVersionUID` when using Java serialization.
- Having a versioning plan for draft data.
- Deploying backward-compatible changes during rolling deployments.
- Having an expiration/restart policy when legacy state cannot be restored.

Never treat session serialization as a long-term business storage contract. Data that must survive across application versions belongs in a database with explicit schema migrations.

## 9. Session Timeouts and Flow Execution Lifecycle

With the default HTTP-session-backed repository, flow executions depend on the session. When a session expires or is invalidated, conversations may be removed; old execution keys can no longer restore the flow.

Common causes:

- User inactivity exceeds the session timeout.
- User logs out and the session is invalidated.
- The session store deletes data due to TTL or eviction policies.
- An administrator invalidates the session.
- Session replication did not finish before a node crashed.

### 9.1. Session Timeout Is Not a Separate Flow Timeout

| Policy | What It Controls |
| --- | --- |
| HTTP session max inactive interval | How long an idle session stays valid before expiring |
| Spring Session `maxInactiveInterval` | Session inactivity TTL in the repository |
| `max-executions` | Maximum flow executions per session |
| `max-execution-snapshots` | Maximum history snapshots in one execution |
| `maxConversations` | Concurrent conversations retained in session by the conversation manager |

Align timeouts across the load balancer, servlet container, Spring Session, and proxies. If a proxy drops cookies early or Redis TTL is shorter than user interaction times, flows will break even while the application is healthy.

### 9.2. Handling Expired Executions

When a request submits a stale execution key, Web Flow may fail to find the execution. Spring MVC's default `FlowHandlerAdapter` may restart the flow upon encountering `NoSuchFlowExecutionException`, depending on scenario and handler configuration.

Applications should define an appropriate UX:

- Display a clear message that the session expired.
- Direct the user to a restart page.
- If a durable draft exists in the database, load the draft and start a new flow execution.
- Never assume uncommitted data in flow scope still exists.

### 9.3. Long-Lived Flows Require Durable Drafts

Spring Session Redis shares and retains HTTP sessions across nodes for the duration of the TTL. It does not automatically turn a flow execution into an indefinitely durable business workflow.

If users need to save and resume applications hours/days later or after logging out:

1. Save draft data in the database.
2. Issue a stable `draftId` and enforce per-user authorization checks.
3. Keep only `draftId` and necessary transient data in the flow.
4. When the user returns, load the draft from the database and launch a fresh flow execution.
5. Use versioning/optimistic locking to detect concurrent draft edits.

Web Flow documentation also recommends durable storage for flow state when long-term save-and-restart is required. Session-based storage suits journeys without long-term pause/restart needs; session expiration before commit can lose unsaved changes.

## 10. Concurrency: Multiple Requests for One Flow Execution

A user can trigger two nearly simultaneous requests:

- Clicking Continue twice.
- Opening the same execution URL in two tabs.
- Refreshing the page while an earlier request is still running.
- Pressing browser Back to submit an old snapshot while a new request is in flight.
- JavaScript sending an Ajax request alongside a form submit.

The flow execution repository uses locking to prevent concurrent requests from mutating the same execution uncontrollably. Still, you must understand the lock's scope in your running setup.

### 10.1. Locking in the Conversation Manager

`SessionBindingConversationManager` stores conversations in the session and exposes a lock timeout. The default lock timeout is 30 seconds. Web Flow's API also provides `FlowExecutionRepository.getLock()` to obtain the lock for an execution key.

Web Flow provides `JdkConcurrentConversationLock`, backed by Java's `ReentrantLock`, synchronizing within a single JVM. In multi-node deployments, never assume a local lock becomes distributed merely because sessions live in Redis; verify which lock implementation your conversation manager actually uses.

If the same conversation can be processed concurrently on two JVMs:

- Use sticky affinity so requests for the same session/conversation hit the same node whenever possible; or
- Provide a distributed locking mechanism/custom conversation manager compatible with the shared store; and
- Test concurrent requests across two real nodes.

A shared session store solves reading the same session across nodes. It does not automatically solve race conditions when two requests mutate a flow execution concurrently.

### 10.2. Lock Timeouts

If one request holds a lock too long, another request waits. Exceeding the lock timeout can cause Web Flow to throw a lock timeout/interruption error.

Reduce risk by:

- Avoiding slow service calls or large file processing inside transitions holding the execution lock.
- Avoiding long synchronous external API calls when asynchronous handling is possible.
- Keeping database transactions short.
- Making `confirm` events idempotent.
- Measuring lock wait time and lock timeout counts.

### 10.3. Preventing Duplicate Confirmations at the Business Layer

Flow locks do not replace database/service idempotency. For example, a user submits Confirm twice or refreshes after a request already created a booking.

Services need their own safeguards:

- Idempotency keys or unique request IDs.
- Unique constraints on operations that must not duplicate.
- Checking booking state before mutating.
- Transactions and optimistic locking.

Never rely solely on JavaScript disabling a submit button to prevent double-clicks.

## 11. Load Balancing and Session Affinity in Practice

### 11.1. Sticky Session with In-RAM Sessions

```mermaid
flowchart TD
    B["Browser + session cookie"] --> LB["Load balancer"]
    LB -->|"Sticky: node A"| A["Node A"]
    A --> SA["Session A in RAM"]
    SA --> FA["Flow execution"]
    B -. "Next request" .-> LB
    LB -. "Still node A" .-> A
```

While node A is healthy, the flow continues. When node A fails, the in-RAM session is lost and the user must restart the flow or recover from a database draft if the application saves one.

### 11.2. Shared Redis Session Scenario

```mermaid
flowchart TD
    B["Browser + session cookie"] --> LB["Load balancer"]
    LB --> A["Node A"]
    LB --> C["Node B"]
    A --> R["Redis session repository"]
    C --> R
    R --> F["Conversation / flow execution"]
```

Requests can land on node A or B because both read the same session repository. When A leaves the cluster, B can still resume the execution provided:

- The session still exists in Redis.
- Session data serializes/deserializes cleanly.
- B runs a compatible version of the flow definition.
- Redis and B's connectivity are healthy.
- Concurrency/locking matches how requests are distributed.

### 11.3. Health Checks and Draining

During deployments or maintenance:

1. Mark the node out of rotation for new requests.
2. Let in-flight requests finish within a grace period.
3. With local sessions, drain long enough or accept that users pinned to that node will have to restart.
4. With shared sessions, verify session writes have flushed before stopping the node.
5. Verify paused flows can resume on remaining nodes.

Sticky sessions can cause one node to accumulate more users than others. Monitor per-node request/session distribution so one node does not overload while others sit idle.

## 12. Session and Flow Execution Security

Sessions and execution keys carry user context and must be protected like sensitive data.

### 12.1. Session Cookies

Configure session cookies according to application security policy:

- `Secure`: transmit only over HTTPS.
- `HttpOnly`: block direct cookie access from JavaScript.
- `SameSite`: choose `Lax`, `Strict`, or `None` based on navigation flows and cross-site integrations; `None` requires `Secure` in modern browsers.
- TLS across the entire path between browser, load balancer, and app; secure connections to Redis/JDBC.

Never place serialized flow state or business data directly into cookies. Cookies should carry only the session identifier managed by the session repository.

### 12.2. Session Fixation and Logout

After authentication, apply session fixation protection via Spring Security/container settings so old session IDs cannot remain valid post-login.

On logout:

- Invalidate the session per policy.
- Remove or terminate related flow executions.
- Prevent resuming flows with old cookies.
- Confirm the shared session store reflects the deletion/invalidation.

### 12.3. CSRF and Authorization

An execution key does not replace CSRF tokens or authorization checks. For form POSTs:

- Enable CSRF protection via Spring Security configuration.
- Enforce record-level authorization in services.
- Never trust IDs in flow scope originating from requests without validation.
- Never log session cookies, CSRF tokens, or secrets.

If execution keys appear in URLs, avoid leaking those URLs into analytics, referrer headers, or public logs unnecessarily.

## 13. Monitoring Performance and Operations

With session-backed flow executions, session size and update frequency noticeably impact performance.

### 13.1. Metrics to Monitor

| Group | Metrics |
| --- | --- |
| HTTP session | Active sessions, sessions created/expired, average and p95 session size |
| Web Flow | Active executions/conversations, executions evicted by limits, snapshots per execution |
| Redis/JDBC | Read/write latency, throughput, timeouts, connection errors, memory/connection pool, evictions or table growth |
| Load balancer | Requests per node, affinity hit rate, failovers, unhealthy/draining nodes |
| Concurrency | Lock wait time, lock timeouts, concurrent requests per execution, duplicate confirms |
| Flow errors | `NoSuchFlowExecutionException`, `NoSuchConversationException`, snapshot not found, serialization failures |
| Application | Request latency p50/p95/p99, CPU, heap, GC, service and transaction errors |

You can attach a `FlowExecutionListener` to track flow lifecycles and record states/outcomes. Never log raw session IDs, cookies, or entire flow scopes.

### 13.2. Measuring Session Size

If each flow execution holds large DTOs and many snapshots, session size grows considerably. With Redis, every session save may trigger serialization and I/O; with replication, large payloads increase inter-node network traffic.

Track:

- Session size p50/p95/p99.
- Executions per session.
- Average and peak snapshot counts.
- Session writes per request.
- Serialization/deserialization duration.
- Redis memory and evictions.

If size climbs, audit objects in `flowScope`, `viewScope`, `flashScope`, and `conversationScope`; replace large entity graphs/lists with IDs and compact DTOs.

### 13.3. Do Not Raise Timeouts Just to Hide Flow Errors

Raising session timeouts reduces flow expirations for slow readers, yet keeps sessions and data alive longer. Pick timeouts based on realistic task completion times, security standards, and session store capacity.

If the business requires resuming across multiple days, persist durable drafts instead of stretching session timeouts to extreme durations.

## 14. Testing Multi-Node Deployments

A test running against a single embedded server cannot verify session affinity or shared session stores. Test with at least two application instances behind a load balancer or test router.

### 14.1. Test Matrix

| Test Case | How to Execute | Expected Result |
| --- | --- | --- |
| Sticky session | Launch on A, send next request via LB | Request routes back to A |
| Shared session | Launch on A, resume directly on B with same session cookie | B restores the exact flow execution |
| Node A restart with local RAM | Launch on A, stop A, then resume | Old flow is gone; app guides user to restart/recover draft |
| Node A restart with Redis | Launch on A, stop A, resume on B | Flow continues if session is valid and state compatible |
| Session timeout | Wait past TTL, then send old execution key | Clear expiration handling, no false success |
| Redis unavailable | Briefly disconnect session store, send request | Error observed and handled; no unintended new execution |
| Serialization | Save realistic DTOs/scope objects, read from another node | Zero serialization/deserialization failures |
| Multiple tabs | Open flows in same session exceeding limits | Older executions handled per configured limit |
| Browser Back | Step through multiple states, press Back | Restores snapshot within retention limit |
| Snapshots disabled | Set `max-execution-snapshots="0"`, then press Back | Unsupported-snapshot behavior handled clearly |
| Concurrent requests | Send two events to same execution nearly simultaneously | Lock/concurrency policy prevents corrupted updates |
| Double confirm | Submit confirm twice | Only one booking created via idempotency/constraints |
| Rolling deployment | Launch flow on old version, resume after new node serves traffic | Legacy state compatible or handled via controlled notice/restart |

### 14.2. Testing Shared Sessions Across Two Nodes

Basic scenario:

1. Start node A and node B running the same application version.
2. Use a browser/test client to create a new session and capture cookies.
3. Send the flow launch request to node A.
4. Extract the continuation URL/execution key from the response.
5. Send the next request directly to node B with the same cookie and execution key.
6. Confirm node B restores the exact state and form data.
7. Complete the flow on B, then verify business data in the database.

This test proves shared sessions actually work—unlike merely verifying that both A and B can ping Redis.

### 14.3. Testing Failover and Drafts

If the business requires zero loss of entered data on node crashes, test two points in time:

- Before the session write is persisted to the shared store.
- After the session write finishes and the response reaches the browser.

Never assume an in-flight request will magically resume intact after a process crash. For critical data, persist drafts or business checkpoints to the database in separate transactions rather than relying solely on sessions.

## 15. Common Issues and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| First request works, next request reports execution not found | Request routed to a node lacking the session | Enable affinity or use session replication/shared store |
| Sticky sessions enabled, yet node crash loses flows | Sessions live only in node RAM | Use replication/shared store or accept restarts with DB drafts |
| Session exists in Redis, yet flow fails to resume | Serializer error, mismatched key/namespace, expired execution, or incompatible flow version | Check session ID, TTL, serializer, namespace, and version |
| Node B misses the latest updates | Async replication or unflushed session writes | Check replication/flush mode and filter ordering |
| Session size grows rapidly | Too many executions/snapshots or storing large objects | Cap executions/snapshots; keep IDs and lean DTOs |
| Browser Back says snapshot missing | Snapshots disabled or evicted | Tune `max-execution-snapshots` for UX |
| User sent back to flow start on session expiration | Execution key invalid and handler restarts flow | Show expiration message; recover from draft if available |
| Same event runs twice | Double-click, retry, or concurrent requests | Idempotency, unique constraints, and lock controls |
| Two nodes update same execution causing a race | Default lock is not distributed | Use sticky affinity per conversation or implement distributed locking |
| Redis/JDBC becomes a bottleneck | Large session payloads or overly frequent writes | Measure latency, shrink payloads, tune store and connection pool |
| Serialization failure during deploy | Session holds classes incompatible across versions | Use stable DTOs, version data, plan rolling deployments |
| Old flow still accessible after logout | Session invalidation missed shared store or key mishandled | Check logout/invalidation and service authorization |

### 15.1. Diagnostic Checklist

1. Identify which nodes handled the launch request and resume request.
2. Verify session cookies are sent completely.
3. Confirm the actual session store: RAM, container replication, or Spring Session.
4. Verify the receiving node reads the same session ID.
5. Verify session TTL remains valid and the conversation still exists.
6. Verify the execution key points to a retained snapshot.
7. Check serialization/deserialization and flow definition versions.
8. Inspect lock waits, lock timeouts, and concurrent requests.
9. Check whether business data was committed/drafted in the database.

Do not look solely at HTTP status codes. Correlate node ID, session repository, flow ID, state ID, and correlation ID in logs.

## 16. Practice Exercises

### Exercise 1 — Choosing Session Affinity

An application runs on two nodes, each keeping `HttpSession` in RAM. The load balancer uses round-robin routing.

**Question:** why can a flow work on the first request and fail on the next?

**Answer:** the second request may hit the other node, which lacks that session's conversation/flow execution. You need session affinity or a session sharing/replication mechanism.

### Exercise 2 — Do Sticky Sessions Protect Against Node Crashes?

The load balancer always routes Browser A to node A. Node A crashes.

**Answer:** no. Sticky sessions only preserve routing while the node stays alive; RAM sessions die with the process. Failover requires replication/shared store or durable drafts.

### Exercise 3 — Does Redis Make Flows Durable Indefinitely?

An app uses Spring Session Redis with a 30-minute TTL. A user returns three days later.

**Answer:** no. The session will have expired and the execution been deleted. To resume days later, store drafts/business state in a database or durable workflow store.

### Exercise 4 — Why Not Store the Entire Entity Graph?

A flow stores a booking entity with multiple lazy collections and proxies in `flowScope`, and the session serializes to Redis.

**Answer:** entity graphs can be huge, hard to serialize, tied to persistence contexts, and sensitive to class versions. Keep compact IDs/DTOs and reload entities via services when needed.

### Exercise 5 — Choosing `max-execution-snapshots`

An application wants to support browser Back across roughly the last 10 steps.

**Hint:** set a finite bound like `max-execution-snapshots="10"` after testing UX. Avoid `-1` unless session size has been measured.

### Exercise 6 — Two Requests for the Same Execution

A user opens the same continuation URL in two tabs, firing events nearly simultaneously that may route to two different nodes.

**Question:** is a Redis shared session enough to prevent races?

**Answer:** not automatically. A shared store lets both nodes read the session; you must ensure lock/concurrency policies hold across nodes. Sticky affinity helps keep one conversation on a single JVM; for true distributed concurrency, add distributed locks or business-layer versioning/idempotency.

### Exercise 7 — Deploying a New Version

Node A runs the old app version while node B runs the new version. Redis holds flow DTOs from the old version.

**Hint:** use backward-compatible DTOs or versioned data. If flow definitions/classes changed incompatibly, drain old executions or prompt users to restart from a durably saved draft.

## 17. Completion Criteria

- [ ] Distinguish HTTP sessions, flow executions, execution keys, and flow execution repositories.
- [ ] Explain how `SessionBindingConversationManager` stores conversations in the HTTP session.
- [ ] Distinguish session affinity from session replication and shared session stores.
- [ ] Understand that sticky sessions do not protect sessions against node crashes.
- [ ] Know how Spring Session Redis/JDBC replaces the `HttpSession` implementation.
- [ ] Configure `max-executions` and `max-execution-snapshots`.
- [ ] Understand `maxConversations` limits and conversation manager lock timeouts.
- [ ] Choose small, serializable objects for flow/session scopes.
- [ ] Distinguish session TTL from long-term draft/workflow persistence requirements.
- [ ] Test resuming on another node, failover, timeouts, serialization, and concurrent requests.
- [ ] Maintain metrics for session size, execution counts, snapshots, Redis/JDBC latency, and lock timeouts.

## 18. Takeaways

- By default, Web Flow stores conversations in the HTTP session via `SessionBindingConversationManager`; the flow execution repository uses the conversation manager to save/restore executions.
- **Sticky sessions** keep requests from the same browser session on one node. They enable RAM sessions to work but do not recover data if a node fails.
- **Session replication** and **shared session stores** let other nodes access sessions; Spring Session can use Redis or JDBC to replace `HttpSession`.
- A shared session store does not automatically solve distributed locking, local caches, or durable business data persistence.
- `max-executions` caps executions per user session; `max-execution-snapshots` caps history snapshots per execution. Snapshots support browser Back.
- `SessionBindingConversationManager.maxConversations` caps concurrent conversations (default 5). Default lock timeout is 30 seconds.
- Data in flow/session scopes must meet the implementation's serialization requirements. Prefer IDs and small DTOs; avoid entity graphs, streams, file bytes, and non-serializable resources.
- Session expiration can lose uncommitted flow executions. To resume across days, store drafts/business state in a database or durable store.
- Test multi-node setups with matching session cookies and execution keys; test failover, rolling deployments, concurrent requests, and idempotency.

## References

- [Spring Web Flow 3.0 Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html)
- [Spring Web Flow 3.0 Reference Guide — Tuning Flow Execution Persistence](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#flow-execution-repository)
- [Spring Web Flow 3.0.1 API — FlowExecutionRepository](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html)
- [Spring Web Flow 3.0.1 API — SessionBindingConversationManager](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/conversation/impl/SessionBindingConversationManager.html)
- [Spring Web Flow 3.0.0 API — JdkConcurrentConversationLock](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/conversation/impl/JdkConcurrentConversationLock.html)
- [Spring Session Reference — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session Reference — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
