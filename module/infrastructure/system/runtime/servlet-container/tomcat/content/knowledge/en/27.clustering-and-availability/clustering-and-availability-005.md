# Session Replication in a Tomcat Cluster

When a Java web application runs on multiple Apache Tomcat instances behind a load balancer, **each HTTP request can be handled by a different node**. If the application stores login state, shopping carts, or session state in a local `HttpSession`, a node going down can cause users to lose their sessions. **Session replication** is a Tomcat mechanism for copying session state to other nodes, supporting recovery after failures and preserving continuity when routing shifts.

However, enabling replication **does not automatically create an always-available, strictly consistent, or zero-data-loss system**. It requires coordinating cluster configuration, session managers, Tomcat Tribes transport, marking the application `distributable`, serializable data, load balancers, timeouts, and failover testing. When misdesigned, replication can also consume excessive network/memory, cause session write contention, or expose sensitive data between nodes.

This lesson presents Tomcat's two common session manager implementations — **`DeltaManager`** and **`BackupManager`** — along with operational principles, configuration examples, testing approaches, and production guarantee limits.

## 1. The Problem of Local Sessions Across Multiple Nodes

A traditional web application may write session state like this:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-103");
~~~

Normally, the session resides in the memory of **the Tomcat instance handling the request**. Consider two nodes:

~~~text
                User
                 |
                 v
           Load balancer
              /     \
             v       v
         Tomcat A  Tomcat B
         Session   Session
         #123      (no #123)
~~~

The login request goes to A. If the next request hits B and B lacks the corresponding session state, the application may treat the user as unauthenticated or create a new session.

Common strategies:

- **Sticky sessions / session affinity:** tries to send requests in the same session to the same node.
- **Session replication:** copies part or all of `HttpSession` state to other nodes for failover.
- **External session store:** stores state in a shared repository (such as Redis or a database via a suitable library/integration).
- **Stateless authentication:** uses designs that reduce reliance on `HttpSession` when business requirements allow.

These approaches are not mutually exclusive. Production setups often combine **sticky sessions with replication** to avoid unnecessary replication churn while still keeping a backup node ready.

## 2. What Is Session Replication?

**Session replication** is the process of propagating changes from an HTTP session on the request-handling node to one or more other nodes in the cluster.

Example:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B

    C->>LB: Login request
    LB->>A: Route to node A
    A->>A: Create HttpSession, setAttribute
    A-->>B: Propagate session state/delta over cluster
    A-->>C: Set-Cookie JSESSIONID
    Note over A,B: B holds a backup copy per config
    C->>LB: Next request, A encounters failure
    LB->>B: Failover to B
    B->>B: Restore/continue from session replica
    B-->>C: Response using still-valid state
~~~

The diagram illustrates the logical flow. **When data is sent, when the replica becomes usable, and how much data can be lost** depend on the manager type, transport mode (sync/async), request completion timing, and where the failure occurs.

Replication normally covers **HTTP session state**; it does not automatically copy heap objects, database transactions, WebSocket connections, or running Java process resources.

## 3. Distinguishing Session Affinity from Session Replication

| Criterion | Sticky Sessions | Session Replication |
|---|---|---|
| Goal | Route requests in the same session to one node | Maintain session copies on other nodes |
| Primary implementation | Load balancer/ingress | Tomcat cluster + session manager |
| Network impact | Does not replicate sessions | Generates replication traffic |
| When primary node dies | May require creating a new session | Can continue if replica is valid/ready |
| When session changes | State lives on handling node | Changes are sent per manager mechanism |
| Requires `Serializable` state | Not required for affinity alone | Usually required for replicated state |
| Solves lost database transactions? | No | No |
| Replaces load balancer health checks? | No | No |

**Sticky only:** users stay stable while the node lives, but lose state when the node dies.

**Replication only:** theoretically allows switching nodes on every request, yet concurrent requests can update state across multiple nodes simultaneously; without affinity and proper synchronization, conflicts arise easily.

**Sticky + replication:** a common combination for stateful servlet apps, though failover, rolling deployments, and network partitions must still be tested.

## 4. What Components Make Up a Tomcat Cluster?

In Tomcat HA architecture, a cluster configuration can include:

| Component | Role |
|---|---|
| `SimpleTcpCluster` | Catalina-level cluster component coordinating replication pieces |
| `Cluster Manager` | Manages replicated sessions for apps, e.g., `DeltaManager`/`BackupManager` |
| `Tomcat Tribes Channel` | Messaging channel between nodes |
| `Membership` | Mechanism discovering cluster members |
| `Sender` | Sends messages to peers |
| `Receiver` | Receives messages from peers |
| `Channel Interceptors` | Assists with message delivery, failure detection, dispatching, etc., per config |
| `ReplicationValve` | Participates in handling session changes tied to request lifecycle |
| `ClusterSessionListener` | Receives cluster session messages and dispatches to the right manager |
| `JvmRouteBinderValve` (when used) | Helps rewrite session ID routes after failover per config |

Exact configuration varies between Tomcat 9, 10.1, and other versions. Never just copy class names expecting every network topology to behave identically.

**Tomcat Tribes is not a load balancer.** Cluster membership/replication must coordinate with an LB tier that decides which nodes receive traffic.

## 5. Does `<Cluster>` Live on `Engine` or `Host`?

Tomcat organizes containers hierarchically:

~~~text
Server
  Service
    Connector
    Engine
      Host
        Context
~~~

A `Cluster` can be placed at the **Engine** or **Host** scope per Tomcat's supported configuration. Placement determines which web applications within that scope are managed by the cluster manager.

Structural placement example, not a runnable configuration:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster">
        <!-- Manager, Channel, Valve, and Listener -->
    </Cluster>

    <Host name="localhost"
          appBase="webapps" />
</Engine>
~~~

This is an **XML structural outline**, lacking operational parameters. A real cluster needs channel membership, receiver address, transport, manager, listeners, and firewall rules per node.

Never insert duplicate Clusters/Managers across both `Engine` and `Host` without understanding scope; nor assume every Context is replicated if an application omits `distributable`.

## 6. Mandatory Application Requirement: `distributable`

An application intending for Tomcat to replicate sessions must be configured suitably for the cluster manager, usually by adding **`<distributable/>`** in `WEB-INF/web.xml`.

Minimal example for a Jakarta Servlet app:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <display-name>Shop Web</display-name>
    <distributable />

</web-app>
~~~

This illustrates Tomcat 10.1 / Servlet 6.0; Tomcat 9 uses the corresponding `javax.servlet` schema/namespace.

Meaning:

- The application declares that its sessions can be distributed across JVMs.
- Tomcat selects the cluster-aware manager when the Context sits within cluster scope.
- Session state must obey distribution and serialization constraints.
- Marking `distributable` **does not open network channels or form a cluster** if clustering is unconfigured.

**Never mark `distributable` while the app still puts non-serializable objects into sessions.** Audit attributes added by third-party frameworks/libraries too, not just team-authored code.

## 7. What Does `HttpSession` Store and What Gets Replicated?

`HttpSession` holds attribute names and objects:

~~~java
session.setAttribute("currentUserId", "user-42");
session.setAttribute("selectedLocale", "vi");
session.setAttribute("cart", cartSnapshot);
~~~

Replication must transfer the required state across JVMs, imposing these rules:

- Session values must be serializable per the manager's mechanism.
- Object classes must exist and be compatible across nodes.
- Data should not depend on process-local resources.
- Never store `Connection`, threads, open sockets, `ServletContext`, or live service beans in sessions.
- Never treat `HttpSession` as a distributed database or source of truth for critical transactions.

`Serializable` is an important technical prerequisite, yet **does not guarantee logical correctness**. A serializable object can still be oversized, sensitive, or mutated inconsistently across two requests.

## 8. What Should a Session Attribute Not Contain?

Examples to avoid:

| Object Type | Why Unsuitable |
|---|---|
| `java.sql.Connection` | Bound to a specific JVM connection pool; cannot meaningfully migrate |
| `Thread`, `ExecutorService` | Process-local execution resources |
| HTTP client/socket/open stream | Tied to the origin node's network/resources |
| `ServletContext`, Spring `ApplicationContext` | Application lifecycle and classloader bound |
| Large Entity/JPA object graphs | Lazy proxies, class versioning, and serialization volume |
| Full product catalogs/caches | Inflates session size; replication wastes RAM/network |
| Raw passwords / long-lived access tokens | Multiplies copies of sensitive data; log/dump exposure |
| Per-user lock/monitor objects | Does not provide distributed locking across nodes |

Prefer storing **user IDs, tenant IDs, cart IDs, state versions, or small snapshots**, reading business data from a store with appropriate consistency.

If an app puts a non-serializable object into a session, outcomes vary by version/manager: replication errors, skipped attributes, or other failures. **Never assume Tomcat safely skips it without state loss.**

## 9. `Serializable` and Object Version Compatibility

Example of a simple session snapshot:

~~~java
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final List<String> itemIds;
    private final long revision;

    public CartSnapshot(List<String> itemIds, long revision) {
        this.itemIds = List.copyOf(itemIds);
        this.revision = revision;
    }

    public List<String> itemIds() {
        return itemIds;
    }

    public long revision() {
        return revision;
    }
}
~~~

`List.copyOf` works in modern JDKs; `String` elements and the resulting list are suitable for Java serialization. Real applications must verify data/cart ownership policies and cap list sizes.

Notes:

- `serialVersionUID` governs Java serialization compatibility checks, **not automatic object schema compatibility**.
- During rolling deployments of differing WAR versions, objects serialized by a new node may fail to deserialize on an old node.
- Renaming classes/packages or changing field semantics can break sessions on failover.
- Nested classes must also be serializable.
- Avoid placing ORM entity graphs and proxies inside sessions.

**Nodes serving the same app need a session state compatibility plan**, not just matching URLs. If compatibility cannot be kept, plan drains, session migrations, or transparent re-login policies.

## 10. Avoid Mutating Objects In-Place Without Signaling Changes

A subtle bug occurs when fetching a mutable object from the session and editing it without calling `setAttribute` again:

~~~java
CartMutable cart =
    (CartMutable) session.getAttribute("cart");
cart.addItem("sku-100");  // mutate in-place
// Missing session.setAttribute("cart", cart) call.
~~~

Some session replication managers rely on **tracking session attribute changes**, so deep mutations inside an object graph may go unnoticed. Replicas on other nodes then retain stale values.

Safer, more explicit approach:

~~~java
CartSnapshot current =
    (CartSnapshot) session.getAttribute("cart");

List<String> newIds = new ArrayList<>(
    current == null ? List.of() : current.itemIds()
);
newIds.add("sku-100");

long nextRevision =
    current == null ? 1L : current.revision() + 1L;

session.setAttribute(
    "cart",
    new CartSnapshot(newIds, nextRevision)
);
~~~

This is a service excerpt; add imports, authorization checks, input validation, and CSRF protection before production use.

**Constructing a new object and calling `setAttribute`** clearly marks when state changed, reducing missed updates and mutable shared-state side effects. However, it does not solve concurrent modifications from parallel requests or cross-node conflicts.

## 11. `DeltaManager`: Replicating Copies Across Members

`org.apache.catalina.ha.session.DeltaManager` is a Tomcat HA session manager designed to distribute session changes across the cluster channel.

Conceptual three-node model:

~~~text
          Tomcat A (primary active request)
            session S version 7
             /             \
            v               v
       Tomcat B           Tomcat C
       copy of S          copy of S
~~~

Key characteristics:

- Session changes can be transmitted to **all other members in the cluster**.
- Each node may hold copies of relevant sessions, increasing memory cost with node and session counts.
- Multi-node broadcasts generate substantial network traffic as member counts grow.
- Easy to reason about in small clusters with few nodes and small sessions.
- Does not turn the cluster into a strongly consistent system; delivery/ordering depend on channel state and failures.

When picking `DeltaManager`, evaluate **cluster membership and network bandwidth**, not just session counts.

## 12. `BackupManager`: Primary and Backup Replica

`org.apache.catalina.ha.session.BackupManager` organizes state differently: for each active session, the cluster designates a primary and backup node role to hold a backup copy per the manager's design.

Conceptual model:

~~~text
          Tomcat A
          session S (active)
               |
               | session backup traffic
               v
          Tomcat B
          session S (backup)

          Tomcat C
          does not necessarily hold a copy of S
~~~

Common comparison:

| Criterion | `DeltaManager` | `BackupManager` |
|---|---|---|
| Copy distribution | Sends to all relevant peers | Typically targets one backup per session |
| Cost as node count grows | Replication RAM/network can grow steeply | Can reduce copy count and traffic |
| Failover | Multiple peers likely hold replicas | Depends on backup location and lookup/recovery path |
| Complexity | Easy to reason about on small clusters | Requires understanding backup ownership and membership |
| Strict consistency | No | No |
| Common fit | Small clusters and simple needs | Larger clusters or reducing replication overhead |

**`BackupManager` does not survive arbitrary multi-node failure combinations.** If both active and backup fail close together or the cluster partitions, recent state can be lost or unreachable. Test your exact topology/failure model instead of trusting a "zero session loss" promise.

## 13. Criteria for Choosing `DeltaManager` vs. `BackupManager`

A practical guideline:

- **2–3 nodes, small sessions, moderate traffic:** `DeltaManager` can be easier to deploy and monitor.
- **Many nodes, high session counts:** `BackupManager` is worth evaluating to cut down replica count.
- **Spanning multiple network regions/sites:** evaluate latency and alternative session store architectures; never assume Tribes HA suits WANs.
- **Mostly stateless apps:** eliminate replication needs altogether instead of paying for unused features.
- **Very frequent state updates:** quantify bytes/update, request rates, retries, and bandwidth.
- **High security/compliance demands:** consider session data traversing multiple nodes and transport trust boundaries.

Never decide based solely on node count. **Measure session size, updates per second, failover recovery time, and state loss rate** in a lab.

## 14. `SimpleTcpCluster` Configuration Skeleton

A minimal **reference example for an isolated staging network**, using `DeltaManager` and multicast membership to illustrate the components:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
        channelSendOptions="8">

        <Manager
            className="org.apache.catalina.ha.session.DeltaManager"
            expireSessionsOnShutdown="false"
            notifyListenersOnReplication="true" />

        <Channel
            className="org.apache.catalina.tribes.group.GroupChannel">

            <Membership
                className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />

            <Receiver
                className="org.apache.catalina.tribes.transport.nio.NioReceiver"
                address="10.0.0.11"
                port="4000"
                autoBind="0"
                selectorTimeout="5000"
                maxThreads="6" />

            <Sender
                className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
                <Transport
                    className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
            </Sender>

            <Interceptor
                className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
        </Channel>

        <Valve
            className="org.apache.catalina.ha.tcp.ReplicationValve" />

        <ClusterListener
            className="org.apache.catalina.ha.session.ClusterSessionListener" />
    </Cluster>

    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

**Important:** this is a teaching example—**do not use verbatim in production**. At minimum, you need:

- Unique, peer-reachable receiver address/port on every node.
- Firewall rules allowing only cluster members onto the Tribes channel.
- Verified multicast membership on staging; many clouds/VPCs/Kubernetes clusters disable multicast.
- Parameters/class names verified against your **exact Tomcat version**.
- Cluster scoped to the right `Engine`/`Host` containing `distributable` apps.
- LB health checks, sticky affinity, session state compatibility, and failover tests.
- Complete security and observability before production rollout.

`channelSendOptions=8` in common Tomcat HA releases selects asynchronous send mode; **never treat this as a guarantee that replicas were safely written before returning the response**. Check constants/defaults and test under network faults on your running version.

## 15. Multicast vs. Static Membership

**Membership** lets nodes track active cluster peers so replication knows where to send updates.

Common models:

| Mechanism | Concept | Notes |
|---|---|---|
| Multicast membership | Nodes announce/receive peer info over a multicast group | Network must support multicast; restrict scope away from untrusted networks |
| Static membership | Explicitly declares members or uses specific config discovery | Requires maintaining configs/IPs/ports on node changes, especially with autoscaling |
| Custom/cloud-aware discovery | Integrates a supported/vetted discovery plugin | Audit implementation, IAM, health, and lifecycle |

Never assume **Kubernetes Service discovery** automatically provides Tomcat Tribes membership. Pod IPs churn frequently, multicast is absent in most cloud CNIs, and node scaling demands a genuinely compatible membership/transport mechanism.

Strictly avoid mixing staging and production nodes on the same multicast group or cluster identity. Cluster messages can contain sensitive session state and reach unintended peers.

## 16. Tomcat Tribes: `Sender`, `Receiver`, and Network Trust

In an HA setup, a `Receiver` listens for replication traffic on a dedicated port while `Sender` connects out to peers. The Tribes port **is not** the HTTP Connector port 8080 or JMX port.

Network diagram example:

~~~text
                     Public HTTPS
                          |
                     Load balancer
                      /        \
                     v          v
               Tomcat A       Tomcat B
              HTTP :8080     HTTP :8080
              Tribes:4000    Tribes:4000
                     <---------->
                  Private cluster VLAN
                     |
                  Database
~~~

Ensure:

- Only authorized nodes can connect to peers' receiver ports.
- Never expose the replication receiver to the Internet.
- Network routing/NAT/advertised addresses are accurately configured.
- Monitor firewall drops, retries, and cluster membership flapping.
- Separate production and test clusters via network policy and identity.
- Apply transport security/authentication supported by your organization's architecture; **never assume the default channel uses TLS**.
- Control code versions and deployment privileges across peers.

Session data is serialized and shipped between JVMs. An untrusted node or tampered channel poses a **severe security risk**. Deploy replication only across trusted, segmented infrastructure with strict membership controls.

## 17. How Sticky Sessions and `jvmRoute` Work Together

Tomcat's `Engine` has a `jvmRoute` attribute. Under route-suffix routing, session IDs can carry a node-identifying suffix:

~~~text
JSESSIONID=3A8E...B125.nodeA
                         ^^^^^
                         route
~~~

Node A example:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- Host / Cluster configured here -->
</Engine>
~~~

Node B uses `jvmRoute="nodeB"` if the load balancer and routing strategy rely on the matching suffix.

Normal workflow:

1. First request hits A.
2. A creates a session and issues a `JSESSIONID` carrying A's route per config.
3. The load balancer reads the route or uses an equivalent affinity mechanism to steer follow-up requests back to A.
4. When A fails, the LB drops A from the pool and sends requests to B.
5. B must have replicated or recoverable session state; otherwise, the user may lose their session.
6. The route inside the session ID/cookie may need updating so future requests do not keep targeting A.

**`jvmRoute` does not configure the load balancer.** The LB must be explicitly configured to parse route suffixes or use its own affinity scheme. Some LBs issue separate cookies and ignore this suffix entirely. Verify behavior on both sides.

## 18. `JvmRouteBinderValve` After Failover

Tomcat provides `org.apache.catalina.ha.session.JvmRouteBinderValve` to help update the route in session IDs when requests fail over to another node, depending on manager/cluster configuration and version.

Configuration skeleton:

~~~xml
<Cluster
    className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

    <!-- Manager, Channel, ReplicationValve... -->

    <Valve
        className="org.apache.catalina.ha.session.JvmRouteBinderValve" />
</Cluster>
~~~

This XML only illustrates Valve placement within `<Cluster>`—it is **not a complete config**.

Verify in staging:

- Does the new session ID carry the failover node's route?
- Is the `JSESSIONID` cookie sent back and used by the browser on subsequent requests?
- Does the LB stop trying to reach the dead node's route?
- Does the receiving node hold the right user/cart state?
- Are there login loops or rapid session re-creations?
- When node A recovers, does the LB maintain stable affinity?

Never treat `JvmRouteBinderValve` as a magic fix for "broken LB configs." It cannot rescue a session that never reached the backup.

## 19. When Sessions Get Replicated

During synchronous Servlet processing, Tomcat HA typically hooks into the **HTTP request lifecycle**, commonly via `ReplicationValve`. Session changes are tracked during request execution, and the manager/channel transmits state near request completion or per implementation design.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Tomcat A
    participant V as ReplicationValve / Manager
    participant B as Tomcat B

    C->>A: POST /cart/add
    A->>A: session.setAttribute(cart, newSnapshot)
    A->>V: Request processing completes
    V->>B: Send session delta/state per config
    Note over A,B: Delivery may be async or acknowledged
    A-->>C: HTTP response
    C->>A: Next request (sticky)
~~~

The diagram does not guarantee exact ACK/response ordering across all `channelSendOptions`. In **asynchronous** mode, the HTTP response and replica arrival occur on different timelines.

Exercise caution when state changes inside:

- Async Servlet callbacks or work detached from the request lifecycle.
- Background schedulers outside HTTP requests.
- WebSocket message callbacks after HTTP Upgrade.
- Concurrent requests mutating the same session.
- Code mutating objects in place without calling `setAttribute`.

**Never assume mutations outside standard request scopes replicate reliably or immediately.** Durable business state belongs in a DB/store built for it rather than `HttpSession` replication.

## 20. Synchronous vs. Asynchronous Replication

Distinguish two dimensions: **when a node sends** and **whether the sender waits for confirmation**.

| Criterion | Asynchronous Send | Synchronous / Acknowledged Send (Per Config) |
|---|---|---|
| Request latency | Can be lower | Can rise while waiting on transport/acks |
| Response finishing before replica ready | Possible | Reduced in certain failure windows, not eliminated |
| During slow network | Queues may build up | Can stall requests / surface errors to the app |
| On sudden node death | Risk of losing final delta | Still vulnerable outside acknowledged conditions |
| Transaction/consensus guarantee | No | No |
| Goal | Better throughput when small state-loss windows are acceptable | Narrow certain state-loss windows at higher latency cost |

Some Tomcat settings use `channelSendOptions` as a **bitmask** controlling send and acknowledgment flags. For instance, `8` commonly selects asynchronous send. **Never guess bitmask values**: check constants and documentation for your exact Tomcat Tribes version.

Even with transport ACKs, verify **what** the ACK confirms: transport/receiver receipt at a specific layer, not a distributed database commit or power-loss durability guarantee.

Session replication is an **HA mechanism with bounded RPO/RTO**, not durable transactional storage.

## 21. The Lost-Update Window on Node Death

Suppose state replicated at T1. At T2, a new request updates the cart and returns an HTTP success response; node A dies before B applies the final delta.

~~~text
T1  B holds cart revision 7
T2  A adds item, cart revision 8
T3  Response sent to client
T4  A crashes
T5  Client fails over to B
T6  B still holds only revision 7
~~~

The user may see the newly added item "vanish." Probability depends on delivery timing and failure mode.

Business-aligned options:

- Tolerate minor UI state loss and allow clients to refresh/retry.
- Commit critical carts/orders to a durable database before confirming success.
- Store only caches or durable-data reference IDs in sessions.
- Use versions/revisions and idempotency to detect/reconcile missing updates.
- If stronger shared-state consistency is needed, evaluate an external session store and matching transaction model.
- Measure **session RPO** with real fault tests; never default to claiming `RPO=0`.

If a request committed an order to the DB before the session replicated, **the order still exists**; the application must rely on the DB and idempotency when checking or returning status rather than placing duplicate orders.

## 22. Concurrent Session Updates Across Two Nodes

A single session can be accessed nearly simultaneously by multiple tabs, parallel requests, or after an LB route shift.

~~~text
Session S, revision 5

Tomcat A: reads revision 5, adds item X -> revision 6
Tomcat B: reads revision 5, adds item Y -> revision 6
Both emit updates along separate paths
~~~

Without application concurrency control, one update can overwrite the other. Replication **is not a distributed transaction manager** and does not eliminate race conditions or provide cross-JVM locks.

Risk-reduction practices:

- Keep sticky affinity stable for normal requests.
- Avoid write-heavy mutable session state.
- Persist critical business data in a DB/store with transactions or compare-and-set.
- Use revisions/versions and conflict handling.
- Never fake a distributed lock with `synchronized(session)`: that lock applies only within the local JVM.
- Fire two parallel POSTs against A and B in staging to observe lost updates.

Even with replicated sessions, **consistency semantics must be designed at the application level**.

## 23. Session Creation, Invalidation, and Expiration

Beyond `setAttribute`, session lifecycles involve:

- `request.getSession(true)`: creates a new session if absent.
- `setMaxInactiveInterval(...)`: sets idle timeout.
- `session.invalidate()`: destroys the session and its attributes.
- Idle expiration / background Manager cleanup.
- Security session ID rotation, e.g., post-authentication.

In a cluster, verify creation/invalidation/expiration **propagate and take effect consistently** across nodes per your manager/configuration.

Cases to test:

1. Login creates a session; B holds a valid replica.
2. Logout invalidates the session; B refuses the old session afterward.
3. Session goes idle past timeout; other nodes do not resurrect expired state.
4. App rotates session ID to block fixation; routes/cookies reflect the update.
5. An isolated node receives invalidation late; enforce time-bounded access policies and re-verification.

**Replication does not replace authentication and authorization.** For sensitive apps, logout or role revocation should use reliable server-side revocation rather than trusting session deltas to reach every node instantly.

## 24. Session Replication Does Not Copy WebSocket Connections

A WebSocket connection is a **live socket bound to a single node**. When that node dies, the connection drops; session replication does not migrate open TCP/WebSocket connections to another node.

If the app uses both `HttpSession` for auth and WebSockets:

~~~text
Browser -- WSS --> Tomcat A (open WebSocket)
                      |
                      | HTTP session replicated
                      v
                   Tomcat B
~~~

When A dies:

- The browser must reconnect the WebSocket to a surviving node.
- Tomcat B may accept the replicated HTTP session if applicable.
- Old sockets, in-memory subscriptions, pending writes, and local room registries do not transfer automatically.
- The app must reauthorize and re-register subscriptions.
- Critical messages require a broker/queue with suitable delivery guarantees.
- Never rely on `HttpSession` replication for WebSocket message delivery or replay.

Likewise, an in-flight request executing when A crashes does not "resume mid-Java-line" on B. Design retries/idempotency and durable business state accordingly.

## 25. How Session Size Impacts RAM and Network

With `DeltaManager` across multiple nodes, storing replicas and shipping updates adds measurable cost. Rough estimate:

\[
\text{Replica memory per node} \approx S \times B
\]

Where:

- `S`: number of active sessions the node must retain replicas for.
- `B`: average session state size in JVM memory, including object graph overhead.

For instance, 100,000 sessions × 4 KiB useful state ≈ 390.6 MiB **before counting object overhead, manager metadata, and serialization buffers**. This only illustrates order of magnitude, not exact heap sizing.

To estimate replication bandwidth emitted by one `DeltaManager` node:

\[
\text{Bytes/s} \approx U \times D \times (N-1)
\]

- `U`: session updates/sec on that node.
- `D`: average serialized delta/update size.
- `N`: nodes receiving copies cluster-wide.

For example, 500 updates/sec at 2 KiB each to 3 peers: roughly **3,000 KiB/s** before headers, retransmits, and transport overhead.

If a session holds a large list or object graph, updating one small field can trigger a much larger serialized payload depending on the manager and object layout. **Measure actual bytes on the wire** instead of assuming deltas are always tiny.

## 26. Replication Traffic and Impact on p95/p99

Under high request rates:

- Serializing session state consumes CPU.
- Temporary allocations increase GC pressure.
- Sending/receiving cluster messages consumes network bandwidth.
- Receiver threads and message processing consume CPU/heap.
- Async queues can back up if a peer slows down.
- ACK/synchronous options can elevate request latency.
- Membership changes can cause bursty state transfers.

Raising `maxThreads` cannot relieve a congested replication channel. Monitor HTTP SLIs, session update frequency, replicated bytes, queues, GC, and network metrics together.

**Shrinking state stored in `HttpSession`** is usually a stronger lever than blindly adding bandwidth or threads.

## 27. When a Node Joins the Cluster: State Transfer

Suppose A and B are serving, and node C boots or rejoins after an outage. C may need to receive existing session state or use manager lookup/backup mechanics to serve properly.

Factors to check:

- Member discovery must accurately identify C as a valid peer.
- Applications and serialized classes must match.
- Bulk session transfer can trigger CPU/heap/network bursts.
- C's readiness may need to wait for startup/session manager initialization.
- The LB should not flood C with full traffic before it is ready.
- With `DeltaManager`, measure startup/state-transfer behavior and timeouts on your exact version.
- With `BackupManager`, primary/backup distribution can shift upon membership changes.

Never assume "Context started" means **session state transfer completed**. Test node joins on staging with realistic session counts and measure latency, memory, replication queues, and errors.

## 28. Rolling Deployments and Session State Versions

Rolling deployment example:

~~~text
Before rollout: A(v1) B(v1)
During rollout: A(v2) B(v1)
After rollout:  A(v2) B(v2)
~~~

Issues:

- V2 may serialize classes with different fields or `serialVersionUID`.
- V1 may fail to deserialize classes introduced only in V2.
- Security principals/framework objects in sessions may differ across versions.
- Application interpretation of session attributes may shift, not just class schemas.
- The cluster may redistribute sessions as nodes leave/rejoin during rollout.

Mitigation steps:

1. Keep session schemas small, stable, and versioned.
2. Verify backward/forward compatibility for both objects and business semantics.
3. Do not introduce non-`Serializable` objects into sessions across upgrades.
4. Canary with both fresh logins and users carrying old sessions.
5. Test session replication between coexisting versions during the rolling window.
6. When compatibility cannot be kept, plan transparent drains or forced re-logins.
7. Maintain a rollback plan; **rollback must also handle session objects created by the newer version**.

A newly deployed WAR starting cleanly does not prove replicas from older nodes can deserialize cleanly.

## 29. Network Partitions and Split-Brain Risks

A network partition occurs when A and B cannot exchange Tribes messages while both still serve HTTP.

~~~text
         Load balancer
          /         \
         v           v
      Tomcat A      Tomcat B
       session S     session S
         |              |
         X--- network --X
         communication broken
~~~

Consequences:

- Each node holds a diverged version of the session.
- Membership views disagree.
- The LB keeps sending user requests across both nodes, creating conflicting state.
- Once the network heals, there is no guaranteed "business-correct" merge.
- Session invalidation/logout fails to reach the partitioned peer in time.

Tomcat session replication **is not a distributed consensus system**. Never treat a "2-node cluster" as providing automatic quorum or strong consistency.

Mitigations:

- Treat membership/replication errors as critical alerts.
- Enforce network isolation and reliable routing.
- Drain partitioned nodes out of traffic per policy when cluster health degrades.
- Store strictly consistent data in a DB/store offering matching guarantees.
- Test failure models: lost peers, asymmetric link drops, slow nodes, short/long partitions.
- Distinguish **failover availability** from **data consistency**.

## 30. When to Use an External Session Store

Another option moves session state off Tomcat's heap into a shared store like Redis or a database **via a supported, well-operated library/session manager**.

Comparison:

| Criterion | Tomcat Tribes Replication | External Session Store |
|---|---|---|
| State location | Distributed among Tomcat nodes | Central store/cluster external to Tomcat |
| Tomcat-specific manager dependency | Yes | Depends on framework/library |
| Copies per node | Governed by `DeltaManager`/`BackupManager` | Governed by the store |
| When autoscaling Tomcat | Membership/transfers must work cleanly | New nodes simply connect to configured store |
| Latency | Inter-JVM serialization/channel | Network hops to store, caching policies |
| Failure domain | Tomcat nodes and replication links | Store and store HA/replication |
| Consistency/durability | Bounded by manager/channel | Governed by store and access protocol; still evaluate |
| Migrating off Tomcat | Potentially coupled | Often cleaner separation of app state |

Never assume "Redis is always consistent" or "a DB never loses sessions": evaluate TTLs, failover, write acknowledgments, cache invalidation, payload size, and access cost.

External store connectors **are not built-in features of every Tomcat distribution**. Verify framework/library versions and security before adopting one.

## 31. Stateless Design Can Be Simpler Than Replication

If every request authenticates via a token/session handle and business state lives in a durable backend, apps can minimize or drop mutable `HttpSession` attributes.

Example:

~~~text
Browser:
  holds secure cookie/session handle

Tomcat A/B/C:
  verifies identity and authorization
  reads cart/orders from shared data store
  avoids keeping critical business state in local heap
~~~

Benefits:

- Node failover relies far less on session replication.
- Rolling deployments become simpler.
- Autoscaling avoids state-transfer traffic spikes.
- Eliminates in-memory object graph conflicts.

Trade-offs:

- Must manage token/session revocation, TTLs, and security.
- The store/backend becomes a critical dependency.
- May increase database/cache read/write load.
- Does not automatically solve distributed consistency or business transactions.

Never store sensitive data or rapidly changing permissions inside a JWT and assume "stateless" means server-side revocation is unnecessary. Base choices on use cases and security policies.

## 32. Session ID and Cookie Security Remains a Separate Requirement

Session replication does not protect session cookies from theft. Apply standard defenses:

- Transmit cookies only over HTTPS/WSS with `Secure`.
- Use `HttpOnly` to block JavaScript access to session IDs.
- Set `SameSite` appropriately for login, CSRF, and cross-site flows.
- Rotate/change session IDs post-authentication to prevent session fixation.
- Restrict `Domain`/`Path`; avoid exposing cookies to untrusted subdomains.
- Consistently invalidate sessions on logout or privilege revocation.
- Never log raw `JSESSIONID` in access logs, traces, or monitoring.
- If a route suffix appears in session IDs, use it strictly for routing—**never treat the suffix as a secret or auth proof**.

Cookie config example in `web.xml`:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

This snippet belongs inside `<web-app>`, not as a standalone XML file. `SameSite` is governed by `CookieProcessor`/framework policies per version—verify interactions with SSO/OIDC.

Replicated session data often contains identities/principals or sensitive attributes: therefore **the cluster's trust boundary carries the same security weight as the session store itself**.

## 33. Securing Tribes Channels and Serialization

Replication channels transmit serialized objects and cluster messages. Key risks:

- Missing network ACLs allowing unauthorized peers to hit receiver ports.
- Spoofed cluster membership or overly broad multicast scopes.
- Session replicas spreading credentials/PII across more nodes than intended.
- Serialization/deserialization of payloads from untrusted peers.
- Mismatched WAR/class versions causing `ClassNotFoundException` or deserialization faults.
- Logs/debug output leaking session attributes or identifiers.
- A compromised node poisoning cluster membership/traffic.

Security checklist:

1. Deploy clusters only inside segmented internal networks.
2. Enforce firewalls/security groups/network policies restricting peers.
3. Never expose Tribes Receiver ports publicly.
4. Never treat multicast discovery as authentication.
5. Evaluate transport security/mTLS/tunneling supported by your organization; **never assume default channels are encrypted**.
6. Patch Tomcat/JDK/cluster libraries per security policy.
7. Never deserialize untrusted Internet payloads into arbitrary Java objects.
8. Avoid placing access tokens, passwords, or deep object graphs in sessions.
9. Restrict access to config files/logs/dumps revealing cluster topology.
10. Test on staging networks matching production topology.

Working Tomcat HA does not prove the cluster channel is secure. Build a dedicated threat model for the replication layer.

## 34. Observing the Cluster to Verify Replication Actually Works

Key signals:

| Group | Metrics / Signals | Interpretation |
|---|---|---|
| Membership | Recognized node count, join/leave events | Spots missing peers or membership flapping |
| Session Manager | Active/expired/replicated session counters if exposed | State volume and lifecycle |
| Replication transport | Messages/bytes sent/received, retries/failures per runtime support | Monitors replication channel health |
| Queues/delays | Send queues, delays where monitoring supports | Detects slow replica delivery |
| JVM memory | Heap/GC, metaspace, allocation rate | Measures serialization and copy overhead |
| Network | Bytes/sec, packet loss, connection failures | Inter-peer bandwidth and reliability |
| HTTP | 5xx, p95/p99 latency, login/session reset rate | Real user impact |
| LB | Backend health, sticky routes, failover counts | Tracks where users are routed |
| Security | Invalidation propagation, unauthorized sessions | Session revocation effectiveness |

Exact MBean names, JMX attributes, logging packages, and counters depend on your **Tomcat/Manager/channel version**. Never hard-code arbitrary ObjectNames and conclude "replication isn't running" when a query misses.

**The strongest proof** is a staging test: write a session attribute on node A, send a follow-up request to B after replication settles, and confirm the value matches—don't just check that two nodes appear in membership.

## 35. Common Error Signatures in Logs

Logs/symptoms to watch:

- Peer connection failures or timeouts.
- Repeated node join/leave events from membership/network issues.
- Serialization / `NotSerializableException` when emitting state.
- Deserialization / `ClassNotFoundException` or `InvalidClassException` after deploys.
- Session not found when LB switches nodes.
- Session ID routes flipping continuously or LB sticking to dead routes.
- Delta update errors or growing replication send queues.
- OOM/GC pauses caused by holding too many session replicas.
- Logout succeeds on A yet B still accepts the old session during an error window.
- Slow session transfer during new node startup destabilizing readiness/liveness.

Attach node IDs, versions, timestamps, and correlation IDs **without leaking raw session IDs/secrets**. Keep log verbosity high enough to investigate without dumping full serialized payloads.

Correlate logs with membership state, HTTP SLIs, LB affinity, network ACLs, and session sizes rather than looking at one exception in isolation.

## 36. A Demo Servlet to Test Sessions Across Two Nodes

To study replication, create an endpoint **in staging only, behind auth/network restrictions**, using no personal data. Jakarta Servlet example (Tomcat 10.1):

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/internal/session-lab")
public final class SessionLabServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        HttpSession session = request.getSession(true);
        Integer value = (Integer) session.getAttribute("counter");

        int current = value == null ? 0 : value;
        int next = current + 1;

        session.setAttribute("counter", next);

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("counter=" + next);
        response.getWriter().println(
            "node=" + System.getProperty("app.node", "unknown"));
    }
}
~~~

In this example:

- `Integer` is serializable, avoiding complex object graphs.
- Each request increments the counter to generate observable state changes.
- `app.node` is a system property set **uniquely on each Tomcat node**, e.g., via approved JVM startup config.
- Does not print `JSESSIONID` or sensitive session attributes.
- Must be **access-restricted** since it creates sessions and mutates state; never expose publicly.
- The counter is strictly a lab exercise, **not a concurrency-safe distributed increment**.

If two requests read and increment the counter simultaneously on two nodes, updates can be lost. Use it to prove **replication happens**, not as a real business counter pattern.

## 37. Step-by-Step Failover Testing on Staging

**Environment:** two Tomcat nodes A/B running the same WAR and session class versions; cluster channel running over a private network; LB configured with sticky affinity and health checks. `/internal/session-lab` accessible only from the authorized lab network.

### Step 1 — Baseline

1. Verify A and B run the planned Tomcat/JDK versions.
2. Verify `jvmRoute` or LB affinity policy on each node.
3. Confirm `<distributable/>` is present and the app is deployed under the right Context.
4. Confirm membership sees all nodes and replication receivers are not publicly reachable.
5. Check ready/health status of each node and routing via the LB.

### Step 2 — Create a Session

Against the protected staging URL, using a cookie jar:

~~~bash
curl -i \
    --cookie-jar lab-cookies.txt \
    --cookie lab-cookies.txt \
    "https://shop-staging.example.test/shop/internal/session-lab"
~~~

Send several more requests with the same cookie jar and observe `counter` incrementing while `node` stays steady due to sticky routing. The cookie file holds a session identifier; **keep it only on a secured lab machine and never commit it to Git**.

### Step 3 — Verify Replica

1. Pick a test session created on A.
2. Wait for the configured/observed replication delivery condition.
3. Confirm cluster logs/metrics show no serialization or send errors.
4. Steer the next request to B via your prepared LB/staging test procedure.
5. Verify the counter/snapshot continues from its previous value.
6. Verify whether the session ID/route updates per policy and cookies update cleanly.

Do not hit B directly while forgetting matching `Host`/Context/cookie path headers. Never use `curl --insecure` to hide certificate issues; configure a valid CA/trust store instead.

### Step 4 — Simulate Node Failure

In a controlled lab environment, stop A from responding right after a request completes or inject an unexpected crash per test plan. The LB should remove A and forward the next request to B.

Verify:

- Which state is preserved, and whether a new empty session is created?
- Does failover/RTO meet the target?
- Were updates lost inside the async replication window?
- Do responses/login redirects ever point back to the dead node?
- Do in-flight requests fail cleanly and can clients retry safely?

**Graceful shutdown differs from an abrupt crash.** Graceful stops give Tomcat a chance to flush state/cleanup, making tests pass artificially easily. To evaluate crash windows, test abrupt kills in authorized staging without disrupting production.

### Step 5 — Node Rejoins

1. Start A back up with approved configuration.
2. Verify membership converges.
3. Measure state transfer or backup redistribution duration.
4. Check readiness and LB routing before sending full load.
5. Verify sessions do not "snap backward" when requests shift nodes.
6. Monitor heap, GC, replication traffic, and error rates post-join.

Lab reports should log node IDs, timestamps, build versions, session revisions/counters, network config, async/sync mode, outcomes, and test limitations.

## 38. Mandatory Negative Test Cases

Passing the happy path is insufficient. Test these scenarios too:

| Case | Outcome to Observe |
|---|---|
| Missing `<distributable/>` | Sessions likely do not replicate; verify active manager |
| Session holds non-`Serializable` object | Logs/errors and state loss behavior per manager |
| Mutable object modified in-place | Replicas may miss the update |
| A dies immediately after response | Check whether the final delta reached B |
| Replication channel blocked one-way | Membership/delivery errors and failover behavior |
| A/B run differing WAR versions | Deserialization/logic schema errors |
| LB not sticky | Conflicts/lost counters on concurrent requests |
| Two concurrent requests edit same session | Lost updates and consistency semantics |
| Node drained from LB while still alive | Route updates/drain stability |
| Session invalidated while peer down | Whether old session remains usable elsewhere |
| Node C joins under high session count | State transfer, CPU/heap/network burst, readiness |
| Receiver port hit from untrusted network | Blocked by ACLs/firewalls |

Never deliberately break production or send unauthorized traffic. Run negative tests in isolated staging with synthetic data and bounded load.

## 39. Runbook: Users Logged Out After Failover

**Symptom:** after a Tomcat node dies, most users are bounced to login despite still sending `JSESSIONID` cookies.

Check in order:

1. Did the LB detect the node down, and which node received the routed request?
2. Did headers/cookies arrive under the right Context path and hostname?
3. Does the session ID carry a route suffix, and how does the LB interpret it?
4. Did the receiving node actually hold a replica of that session?
5. Does the webapp declare `<distributable/>`, and is the cluster manager attached?
6. Is cluster membership complete, with Receiver/Sender channels mutually reachable?
7. Are there serialization errors, incompatibilities, or delta transfer timeouts?
8. Had the session expired or been invalidated prior to the outage?
9. Did session ID rotation after login/logout introduce a mismatch?
10. Are security framework attributes serializing and restoring cleanly?
11. Could B's copy be stale due to async replication lag?
12. Did a rollback/canary leave two incompatible session schemas running concurrently?

**Never "fix" this by disabling authentication or setting infinite cookie lifetimes.** When safe session recovery is impossible, prompting users to re-authenticate is safer than trusting uncertain auth state.

During recovery, monitor login failure/session reset rates, 5xx, p99, cluster membership, and replication errors—not just green LB health.

## 40. Runbook: Session Replication Slowing Down the Cluster

**Symptom:** after enabling clustering, response latency climbs, CPU/GC spikes, or inter-node network traffic surges.

Steps:

1. Compare baselines before/after enabling replication under identical workloads.
2. Measure active sessions, average session size, and updates/second.
3. Hunt down oversized attributes or attributes needlessly rewritten on every request.
4. Check how many peers `DeltaManager` broadcasts to.
5. Inspect `channelSendOptions`, send queues, send failures, and Receiver capacity.
6. Look for serialization errors/retries amplifying traffic.
7. Watch heap allocation rates, GC pauses, and process CPU.
8. Verify LB sticky routing to prevent concurrent cross-node writes and needless hopping.
9. Shrink session state to small IDs/snapshots.
10. For large clusters, benchmark `BackupManager` or an external session store rather than scaling `DeltaManager` blindly.
11. Apply config changes only with canarying and rollback readiness.
12. Re-run crash/failover tests after tuning to ensure overhead wasn't cut by breaking recovery.

Never blindly raise `maxThreads`/`maxHeap` if oversized session state or a congested replication channel is the real culprit. Fix data modeling and topology first.

## 41. SLO, RPO, and RTO for Sessions

High availability design requires explicit targets:

- **Availability SLO:** percentage of requests or user journeys succeeding over time.
- **RTO (Recovery Time Objective):** maximum acceptable time for traffic to recover after a node failure.
- **RPO (Recovery Point Objective):** maximum tolerable state/data loss measured in time or updates.
- **Blast radius:** fraction of users/sessions impacted when a node or replication link fails.
- **Graceful drain window:** time allowed for the LB to stop new traffic and let in-flight work finish.

Example product targets:

~~~text
Node failover detection: under 15 seconds
Authenticated browsing: continues without re-login
Cart state: tolerates losing the latest UI edit and refreshing
Order/payment state: MUST NOT rely on session; must be durable in DB
~~~

These figures are example targets to verify, not Tomcat guarantees.

If requirements demand "never lose a cart edit" or "instant global logout on all nodes," session replication alone may not suffice; use a centralized durable/revocation store with proper concurrency design.

## 42. Production Checklist Before Enabling Session Replication

- [ ] Clearly justified why replication is needed over sticky-only, stateless, or an external store.
- [ ] Application declares `<distributable/>` matching the Servlet/Tomcat schema version.
- [ ] Every replicated session attribute is `Serializable`, compact, and version-compatible.
- [ ] No `Connection`, `Thread`, sockets, large caches, or long-lived credentials in `HttpSession`.
- [ ] Explicit `setAttribute` calls accompany state changes, avoiding untracked in-place mutations.
- [ ] Selected `DeltaManager` or `BackupManager` based on node count, session size, and failover targets.
- [ ] Know the exact `Engine`/`Host` scope of `<Cluster>` and which Contexts are cluster-managed.
- [ ] Membership/Tribes Sender/Receiver and ports verified inside the private network.
- [ ] Never assumed multicast works in cloud/Kubernetes without testing.
- [ ] Replication receiver unreachable from untrusted networks.
- [ ] Network ACLs, cluster trust, deserialization risks, and data classification evaluated.
- [ ] Nodes run compatible JVM/Tomcat versions and serialized session schemas.
- [ ] LB sticky policy and `jvmRoute` align with app/Manager config.
- [ ] If using `JvmRouteBinderValve`, verified post-failover cookies/routes.
- [ ] Asynchronous vs. synchronous send behavior and lost-update windows tested.
- [ ] Login, logout, session invalidation, ID rotation, and idle timeouts tested.
- [ ] Strategy ready for revoking permissions/sessions during network partitions.
- [ ] Tested two concurrent requests updating the same session across different nodes.
- [ ] Tested node joins/leaves, crashes, network failures, and rolling deployments.
- [ ] Budgeted heap/network/CPU replication cost against session size and node count.
- [ ] Metrics collect membership, replication errors, busy threads, GC, LB routes, and HTTP SLIs.
- [ ] Backup/failover policies configured for shared dependencies like DBs and message brokers.
- [ ] Never treating session replication as durable backup for order/payment transactions.
- [ ] Runbooks exist for session loss, replication slowdowns, schema mismatches, and re-login fallback.
- [ ] Staging evidence and rollback plans prepared before cluster-wide enablement.

**Conclusion:** Session replication in a Tomcat cluster lets nodes share `HttpSession` state to preserve continuity when an instance disconnects or stops. **`DeltaManager`** generally suits broad replication across small clusters; **`BackupManager`** reduces replica count and overhead in larger clusters. Both require `<distributable/>`, serializable session data, trusted Tribes membership/networking, coordinated LB routing, and real failover testing. Replication does not provide distributed transactions, migrate open WebSockets, or guarantee zero data loss; critical business state belongs in durable systems with clear concurrency, authorization, and recovery semantics.
