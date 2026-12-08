# `DeltaManager`, `BackupManager`, and Choosing the Right Scope

In a Java web system running on **Apache Tomcat**, placing multiple Tomcats behind a load balancer distributes load and keeps the service running when one node goes down. However, if the application holds state in each JVM's own **`HttpSession`**, a request failing over from node A to node B may no longer find the shopping cart, login identity, or in-progress workflow step.

Tomcat provides **session replication** through its clustering subsystem, where **`DeltaManager`** and **`BackupManager`** are the two primary options. Both address preserving HTTP sessions on node failure, yet differ significantly in copy count, network traffic, memory usage, operational complexity, and failover behavior.

This lesson belongs to the **Clustering and Availability** chapter of the **`RUNTIME_SERVLET_CONTAINER_TOMCAT`** module. It progresses from Tomcat/Tribes cluster architecture, session management mechanics, and each Manager's trade-offs to configuration, testing, monitoring, security, and production decisions. The focus is understanding **when `DeltaManager` makes sense, when `BackupManager` makes sense, and when neither should be used**.

## 1. The Starting Problem: A Tomcat Cluster Does Not Automatically Mean Session HA

Consider two instances:

~~~text
                          +------------------+
Browser --HTTPS--> LB --->| Tomcat A         |
                          | /orders          |
                          | HttpSession S123 |
                          +------------------+

                          +------------------+
                      --->| Tomcat B         |
                          | /orders          |
                          | Lacks S123       |
                          +------------------+
~~~

With a local session manager such as standard **`StandardManager`**, session S123 on A does not automatically appear on B merely because two Tomcats share a load balancer.

If A dies:

1. The LB detects A is unhealthy.
2. Subsequent requests route to B.
3. B cannot find the corresponding session unless state was shared or replicated.
4. Users may have to log in again or lose unsaved state.

**Load balancing** handles request routing and traffic distribution. **Session replication** handles copying part of HTTP session state. **High availability** requires coordinating both alongside dependencies and recovery strategies.

### 1.1. Not Every Application Needs Replication

A stateless REST API using tokens, or an app storing sessions in a reliable external store, may not need session replication between Tomcat JVMs at all.

When an application holds significant state in `HttpSession` and must avoid losing sessions on node failure, state-sharing solutions—including `DeltaManager` and `BackupManager`—become relevant.

### 1.2. Define HA Goals Up Front

| Goal | Example Questions |
|---|---|
| Availability | If a node fails, can users keep accessing the service? |
| Session continuity | Do shopping carts and login state survive? |
| RTO | How long until requests route to a healthy node? |
| Session RPO | Can the most recent session edits be lost? |
| Post-failover capacity | Do surviving nodes have enough headroom for the traffic? |
| Consistency | Can two concurrent requests update a session conflictingly? |
| Operability | Can operators detect and handle cluster partitions or stale state? |

Tomcat session clustering **does not by default provide distributed transactions with RPO = 0**. Clarify this boundary before choosing a Manager.

## 2. HTTP Sessions Differ from Users, Connections, and Business Data

An **`HttpSession`** is managed by the Servlet container, typically referenced by the browser via the **`JSESSIONID`** cookie. It is **not**:

- A TCP connection.
- A WebSocket Session.
- A JDBC transaction.
- A unique user account.
- A committed database record.
- The entire JVM state.

Example:

~~~java
jakarta.servlet.http.HttpSession session =
        request.getSession();

session.setAttribute("cartId", "cart-123");
~~~

For Tomcat 9 apps, Servlet types live in **`javax.servlet`**; for Tomcat 10.1+, **`jakarta.servlet`**. Replication rules do not turn `HttpSession` into a database.

A single user can open multiple `HttpSession` instances across browsers. Replicating sessions does not automatically synchronize business state across tabs if application updates are unsafe.

### 2.1. Store Only What Belongs in a Session

Prefer storing:

- IDs or small DTOs, `Serializable` as required.
- Recoverable temporary UI state.
- Minimal identity/roles, re-verified when needed.
- Session-scoped metadata rather than live JVM resources.

Avoid storing:

- JDBC `Connection`, `Statement`, `ResultSet`.
- `Thread`, `ExecutorService`, sockets, WebSocket connections.
- Long-lived `EntityManager` / ORM Sessions.
- File handles or native resources.
- Huge object graphs or unnecessary secrets.

Even a `Serializable` object can still be problematic: payload size, serialization cost, and cross-version compatibility remain concerns.

## 3. Components of Tomcat Clustering

Tomcat clustering typically relies on these components:

| Component | Role |
|---|---|
| **`SimpleTcpCluster`** | Coordinates cluster components at `Engine` or `Host` scope |
| **Session Manager** | Manages Context HTTP sessions, selecting `DeltaManager` or `BackupManager` |
| **Apache Tribes Channel** | Handles inter-member communication: membership, messaging, and transport |
| **Membership** | Discovers which nodes belong to the cluster |
| **Sender/Receiver** | Sends and receives messages across inter-node connections |
| **`ReplicationValve`** | Participates in detecting and sending session changes along the request lifecycle |
| **`ClusterSessionListener`** | Receives incoming session replication messages |
| **`JvmRouteBinderValve`** | Supports rewriting session ID routes on failover with LB affinity, when configured |

~~~mermaid
flowchart TD
    A["Client / LB"]
    B["Tomcat A /orders"]
    C["HttpSession Manager A"]
    D["Tribes Channel A"]
    E["Tribes Channel B"]
    F["HttpSession Manager B"]
    G["Tomcat B /orders"]

    A --> B
    B --> C
    C --> D
    D <-->|"Cluster messages"| E
    E --> F
    F --> G
~~~

A cluster can sit at **`Engine`** or **`Host`** scope in Tomcat config. Scope determines which web applications participate in clustering.

### 3.1. Clustering Does Not Deploy WARs Automatically

Adding `SimpleTcpCluster` **does not** automatically copy WARs, class files, context descriptors, or JNDI configs across nodes. Every node expected to serve a Context must receive compatible application deployments through a dedicated release process.

### 3.2. Apache Tribes Is Not a Distributed Database

Tribes provides membership and message delivery. It does not supply full durable storage, transaction logs, or strong consistency like a distributed database.

If two nodes die together or the cluster partitions, non-durably persisted data still risks being lost.

### 3.3. The Cluster Channel Is a Security Surface

Membership and replication traffic must traverse a trusted network protected by firewalls/ACLs and matching security controls. Never expose receiver ports or multicast membership to Internet clients.

If encryption/authentication between nodes is required, verify transport options supported by your exact Tomcat/Tribes version; **never assume replication traffic is encrypted automatically** merely because public HTTPS uses TLS.

## 4. What Is `DeltaManager`?

**`DeltaManager`** is a Session Manager that distributes session changes across cluster members. Its classic pattern is **all-to-all replication**: sessions for the application are replicated across participating nodes in the cluster rather than kept on a single backup node.

~~~mermaid
flowchart LR
    A["Tomcat A<br/>Primary request"]
    B["Tomcat B<br/>Session replica"]
    C["Tomcat C<br/>Session replica"]
    D["Tomcat D<br/>Session replica"]

    A -->|"Session delta"| B
    A -->|"Session delta"| C
    A -->|"Session delta"| D
~~~

When a request completes on A and updates `HttpSession`, replication transmits those tracked deltas over the channel to remaining members.

**Delta** here means sending tracked updates rather than necessarily re-serializing and shipping the entire session on every HTTP request. When a new node joins, initial state transfer/sync occurs with a cost very different from small ongoing deltas.

### 4.1. Advantages of `DeltaManager`

- Relatively straightforward data model in small clusters.
- Multiple nodes hold session copies ready for failover.
- No need to designate or locate a single backup owner per session.
- Great for learning and testing clustering across two or a few nodes.

### 4.2. Trade-Offs of All-to-All

Suppose N nodes replicate sessions together:

- Every session edit may need to go to many peers.
- Every node retains copies of many sessions.
- As N grows, replication network traffic, serialization CPU, and memory footprint rise.
- When nodes join/restart, initial state sync can create substantial load.
- Large clusters with busy stateful apps can exceed network/memory budgets.

Thus `DeltaManager` suits **small, stable clusters with compact sessions and controlled update rates**, rather than large clusters with thousands of rapidly mutating sessions.

### 4.3. Does `DeltaManager` Prevent All Session Loss?

No. For example:

- A dies before the delta finishes sending/arriving.
- Peer nodes lose network connectivity briefly.
- State transfer has not yet completed.
- Session objects fail serialization or deserialization.
- Concurrent requests write conflicting state.
- An entire failure domain or multiple nodes fail simultaneously.

Treat replication as **reducing the probability of session loss**, not guaranteeing the last edit always exists everywhere.

## 5. What Is `BackupManager`?

**`BackupManager`** is also a clustering Session Manager in Tomcat, following a **single backup copy per session** model instead of replicating full session sets to every node.

~~~mermaid
flowchart LR
    A["Tomcat A<br/>Session primary"]
    B["Tomcat B<br/>Session backup"]
    C["Tomcat C<br/>Does not hold a copy by default"]
    D["Tomcat D<br/>Does not hold a copy by default"]

    A -->|"Session changes"| B
~~~

The cluster maintains placement metadata to track backup owners and manage backup copies. Backup assignments can shift when members join or leave depending on implementation behavior.

### 5.1. Advantages of `BackupManager`

- Sessions do not require copies on every node.
- Generally saves memory and network bandwidth compared to all-to-all in larger clusters.
- Reduces the number of copies produced per session update.
- Scales better to larger node counts when the app and topology are thoroughly tested.

### 5.2. Trade-Offs of `BackupManager`

- Must manage backup locations and membership changes.
- Failover paths are more complex when the next request lands on a node lacking a direct copy.
- Backup availability and recovery paths must be verified, not assumed from LB routing alone.
- Losing both primary and backup together can lose the session.
- Node joins/leaves/partitions and state reassignment add edge cases.
- Requires monitoring cluster maps, replication failures, and actual session recovery.

**`BackupManager` does not create a shared session database or guarantee every node instantly holds every session.** Lookup/recovery paths must be tested on your exact Tomcat and LB topology.

### 5.3. Why `BackupManager` Is Not Always the Automatic Upgrade

A 2-node pool with a few hundred small sessions gains little from the extra complexity. As node counts and session update rates climb, replication savings become far more noticeable.

Base the choice on RTO/RPO targets, operational complexity, and failover test results—not just the word "backup."

## 6. Comparing `DeltaManager` and `BackupManager`

| Criterion | `DeltaManager` | `BackupManager` |
|---|---|---|
| Replica scope | Replicates sessions to relevant cluster nodes | Primary plus one backup per session |
| Common label | All-to-all replication | Primary–backup replication |
| Cost per update | Scales with target node count | Fewer copies; carries backup metadata overhead |
| Cluster-wide memory footprint | Large when every node holds many sessions | Generally lower in larger clusters |
| New node joining | May trigger large state transfer | Requires backup/metadata reassignment |
| Failover | Many nodes likely already hold replicas | Depends on backup location and recovery path |
| Typical sweet spot | Small, few nodes, compact sessions | Larger clusters aiming to avoid all-to-all |
| Operational complexity | Usually easier to reason about | Requires testing membership/backup placement |
| Absolute zero-loss guarantee | Not absolute | Not absolute |
| Replaces JNDI/DB replication? | No | No |

This table provides architectural guidance, not fixed throughput or uptime guarantees. At any node count, actual efficiency depends on session size, mutation rate, Context count, and network behavior.

### 6.1. Estimating Copy Counts

If the system holds S logical session state units across N nodes:

- Under simple full all-to-all replication, total copies across the cluster approach **N × S**.
- Under primary + single backup, total copies approach **2 × S**.

This is a conceptual aid, **not an exact JVM memory formula**: exclude neither object overhead, hash maps, serialization buffers, metadata, placement, expiration, nor implementation caches.

### 6.2. Network Fan-Out

If a node processes K session updates:

- `DeltaManager` sends updates across peers with roughly **N−1** fan-out in the basic model.
- `BackupManager` typically sends to one backup, plus membership/map management overhead.

When update rates or payloads grow large, all-to-all costs escalate quickly. Still, measure bytes/sec, serialization CPU, and failover under load before choosing.

## 7. Common Prerequisites Before Enabling Session Replication

Clustering helps only when the application meets several prerequisites.

### 7.1. Mark the Webapp `distributable`

In `web.xml`, include the **`distributable`** element per the Servlet specification.

Example structure for Servlet 6.0 / Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <distributable/>
</web-app>
~~~

Tomcat 9 / Servlet 4 uses a different namespace and `web.xml` version. `<distributable/>` signals that the app is built for distributed environments; it **does not automatically make session objects `Serializable` or activate Tribes networking** if no Cluster is configured.

### 7.2. Nodes Must Serve Compatible Applications

- Identical Context paths (e.g., `/orders`).
- Compatible WARs and class definitions to deserialize sessions.
- Compatible authentication/session policies.
- Matching Manager strategy across the cluster.
- Compatible Tomcat/Tribes versions permitted to cluster together.
- Database schemas and downstreams compatible with mixed-version rollouts.

Never deploy `/orders` v1 on A and a serialization-incompatible `/orders` v2 on B while expecting sessions to fail over smoothly.

### 7.3. Session Attributes Must Support Serialization

~~~java
import java.io.Serializable;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() { return cartId; }
    public int getItemCount() { return itemCount; }
}
~~~

Across Tomcat session replication configs, values placed into `HttpSession` must be **`Serializable`** to travel between nodes.

Non-serializable fields, oversized object references, or incompatible class changes can break replication or restoration. Prefer small, stable DTOs over complex domain object graphs.

### 7.4. Never Keep Live Resources in `HttpSession`

Never store `Connection`, `ServletRequest`, `ServletResponse`, live sockets, `ExecutorService`, locks, classloaders, or heavy web application contexts in `HttpSession`.

Even if wrapped in a `Serializable` shell, such handles have no valid meaning after deserializing on another JVM.

## 8. Updating Sessions Properly So Deltas Are Tracked

A classic bug is retrieving an object from the session, mutating an internal field, and forgetting to call `setAttribute()` again.

**Example prone to missed tracking:**

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item);
// Missing session.setAttribute("cart", cart) after mutation.
~~~

Depending on the Manager and dirty-tracking mechanics, in-place mutation may **not be recorded as a session attribute change for replication**.

**Safer pattern:**

~~~java
Cart cart = (Cart) session.getAttribute("cart");
Cart updated = cart.withAddedItem(item);

session.setAttribute("cart", updated);
~~~

Use immutable objects/DTOs and explicitly call **`setAttribute`** after updates. Even with mutable objects, proper concurrency and serialization policies remain necessary.

### 8.1. Delta Tracking Is Not Bytecode Field-Level Watching

Tomcat does not instrument bytecode to watch arbitrary field mutations on Java objects. Delta replication tracks session operations monitored by the Manager per its implementation.

Never assume `cart.getItems().add(x)` automatically produces a delta packet for peer nodes.

### 8.2. Mutation Paths to Test

- `setAttribute` / `removeAttribute`.
- Invalidation / logout.
- New session creation.
- Multiple attribute changes within one HTTP request.
- Async requests or background threads mutating sessions.
- Two browser tabs concurrently updating the same session.
- Sessions expiring mid-request or during failover.

Replication timing may depend on request completion, `ReplicationValve`, and Manager options; never treat `setAttribute` as a distributed transaction commit.

## 9. Replication Timing and Consistency Boundaries

Simplified flow:

~~~mermaid
sequenceDiagram
    participant Client as Browser
    participant LB as Load Balancer
    participant A as Tomcat A
    participant B as Tomcat B

    Client->>LB: Request with JSESSIONID
    LB->>A: Route request
    A->>A: Process Servlet, setAttribute()
    A->>B: Session update via Tribes
    A-->>LB: HTTP response
    LB-->>Client: Response
    Note over A,B: Ordering and confirmation depend on config
~~~

This diagram illustrates conceptual interactions. Actual dispatching, send timing, synchronous/asynchronous channel options, and error handling govern observed ordering and latency.

### 9.1. Never Treat HTTP 200 as Durable Replica Confirmation

A request can return 200 before replication messages finish reaching peers, particularly in asynchronous mode. If the primary fails right then, the newest change may be missing on failover.

### 9.2. Replication Does Not Prevent Lost Updates Either

Two concurrent requests on the same or separate nodes can read the same snapshot and write conflicting values. Session replication does not linearize cart updates into serializable transactions.

For critical business data, use versioning/optimistic locking or database transactions rather than sessions alone.

### 9.3. RPO and RTO Must Be Measured via Failover Tests

- **Session RPO:** maximum session data loss possible during failover.
- **RTO:** how long it takes the LB to detect failure, re-route, and restore normal service.

Never claim `RPO=0` or sub-second RTO without testing your actual topology.

## 10. Minimal Configuration to Learn Tomcat Clustering

The example below shows **`SimpleTcpCluster` with `DeltaManager`** inside Tomcat's `Host`. Test only on an **isolated staging network allowing multicast**; this is not a copy-paste production baseline.

Snippet in **`server.xml`**, placed inside the appropriate `Host`:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false">

    <Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
             channelSendOptions="8">

        <Manager className="org.apache.catalina.ha.session.DeltaManager"
                 expireSessionsOnShutdown="false"
                 notifyListenersOnReplication="true" />

        <Channel className="org.apache.catalina.tribes.group.GroupChannel">

            <Membership
                className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />

            <Receiver
                className="org.apache.catalina.tribes.transport.nio.NioReceiver"
                address="auto"
                port="4000"
                autoBind="100"
                selectorTimeout="5000"
                maxThreads="6" />

            <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
                <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
            </Sender>

            <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
        </Channel>

        <Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
        <Valve className="org.apache.catalina.ha.session.JvmRouteBinderValve" />

        <ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
    </Cluster>
</Host>
~~~

This snippet is a **fragment of `server.xml`**, not a complete file. It must sit inside a valid `Service`/`Engine`/`Host` hierarchy for your Tomcat setup. Verify class names, properties, and clustering options against your **exact Tomcat version** before deploying.

### 10.1. Purpose of Each Component

- **`SimpleTcpCluster`:** enables cluster integration at `Host` scope.
- **`DeltaManager`:** selects the session management strategy.
- **`GroupChannel`:** Apache Tribes messaging channel.
- **`McastService`:** discovers members via UDP multicast in this sample.
- **`NioReceiver`:** receives cluster messages over TCP.
- **`ReplicationTransmitter`/`PooledParallelSender`:** sends messages to peers.
- **`TcpFailureDetector`:** helps detect unreachable nodes.
- **`ReplicationValve`:** hooks replication into the HTTP request lifecycle.
- **`JvmRouteBinderValve`:** assists updating session ID routes after failover per config.
- **`ClusterSessionListener`:** handles incoming cluster session messages.

### 10.2. Configuration Must Match Real Networking

Multicast is commonly blocked or unsupported in clouds, container networks, and Kubernetes. In those environments, adopt a supported discovery mechanism—such as static membership via the appropriate versioned interceptors/extensions—instead of trying to force multicast onto unsupported networks.

Never build `StaticMembershipInterceptor` configs by copying member IDs/ports from another version's docs without verifying them.

### 10.3. Receiver Ports, Firewalls, and Multiple Tomcats on One Machine

If two Tomcat JVMs share a host, they cannot bind identical listening addresses/ports. `NioReceiver` can auto-select within the `autoBind` range, yet production requires a **clear network inventory and firewall policy**.

Allow membership/replication traffic **only among trusted cluster members**, never exposing those ports to the Internet.

### 10.4. Understanding `channelSendOptions` Properly

Using `channelSendOptions="8"` typically selects asynchronous sending in Apache Tribes; it affects latency and knowledge of delivery/receipt.

Never assume changing a number yields automatic "synchronous durable replication." Check your Tribes version's constants/options and test failure modes, latency overhead, acknowledgments, and lost-update behavior.

## 11. Swapping `DeltaManager` for `BackupManager`

In the same `<Manager>` slot inside `<Cluster>`, you can select:

~~~xml
<Manager
    className="org.apache.catalina.ha.session.BackupManager"
    expireSessionsOnShutdown="false"
    notifyListenersOnReplication="true" />
~~~

This illustrates **selecting the strategy**, not a one-line edit that eliminates testing. The entire Cluster, membership, channel, valves, `<distributable/>` app, and LB must coordinate properly.

### 11.1. Never Configure Two Session Managers Simultaneously

Do not stack both `DeltaManager` and `BackupManager` for the same Context expecting them to back each other up. Pick one strategy per app and keep the topology consistent.

### 11.2. Consistency Across Cluster Nodes

Nodes participating in the same cluster and Context must share compatible Managers, protocols, session formats, and applications.

Never run `DeltaManager` on half the nodes and `BackupManager` on the rest without a supported migration design and thorough testing. Mixing them is not a safe rolling upgrade trick.

### 11.3. `Host` Scope vs. `Context` Scope

A `<Cluster>` placed at `Host` applies to distributable Contexts under that Host. While convenient when all apps want replication, it creates risks if some apps have non-`Serializable` attributes or do not need clustering.

Before enabling at `Host`/`Engine`, inventory Contexts, Manager policies, session sizes, traffic, and memory budgets. When apps have differing needs, consider narrower scoping or version-appropriate Manager config.

## 12. `jvmRoute`, Sticky Sessions, and LB Failover

Each Tomcat node's `Engine` can define a unique **`jvmRoute`**:

~~~xml
<!-- Tomcat A: inside server.xml Engine structure -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-a">
    <!-- Host and applications -->
</Engine>
~~~

~~~xml
<!-- Tomcat B -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-b">
    <!-- Host and applications -->
</Engine>
~~~

Some load balancers read the `JSESSIONID` route suffix to target the matching node. The LB must actually be configured for this routing; **setting `jvmRoute` on Tomcat does not make the LB sticky by itself**.

### 12.1. What Benefits Does Sticky Routing Bring?

- Cuts requests hitting nodes that do not primarily own the session state.
- Reduces replica fetch/recovery overhead across many topologies.
- Improves cache/session data locality.
- Reduces complications from interleaved requests hitting different nodes.

However, affinity can also introduce **load imbalance** when active users cluster onto a single node.

### 12.2. When Node A Drops

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B

    User->>LB: Request with session route node-a
    LB->>A: Forward
    Note over A: Node A unresponsive
    LB->>B: Failover request per policy
    B->>B: Locate/recover session replica if present
    B-->>LB: Response
    LB-->>User: Response
~~~

Whether B recovers state depends on whether the session replicated, the `BackupManager`/`DeltaManager` mechanics, network membership, app compatibility, and recovery paths. The LB alone never guarantees stateful failover.

### 12.3. Role of `JvmRouteBinderValve`

When failover succeeds, `JvmRouteBinderValve` can help rewrite the session ID's route suffix to the new node so LB affinity stabilizes again.

This does not recreate sessions on every request or turn the LB into a session store. Verify `Set-Cookie`, route suffixes, and identity across failover on your exact Tomcat/LB versions.

### 12.4. Health Checks and Draining

The LB should keep unready nodes out of new connections, and readiness accurately reflects application health only when pointed at the right Context. During rolling deployments, drain according to session/long-request behavior and capacity headroom.

Never probe HTTP 200 on the default `ROOT` page as a health check for an application deployed under `/orders`.

## 13. Memory Sizing by Cluster Scale

A simple estimation exercise:

~~~text
Total logical HTTP sessions: 10,000
Application data per session: 20 KiB
Nodes: 4

Logical session data: ~200 MiB

DeltaManager, full-replica model per node:
  ~4 full copies -> ~800 MiB of application data

BackupManager, primary + one backup:
  ~2 full copies -> ~400 MiB of application data
~~~

These figures intentionally omit object headers, hash maps, serialization buffers, JVM structures, replication metadata, per-node skew, and caches. They serve only to show how **replica count shifts the memory budget**.

### 13.1. Session Size Matters More Than Raw User Count

Two apps each holding 10,000 sessions:

- App A stores 2–3 tiny identifiers.
- App B stores hundreds of objects, full carts, and large lookup data.

App B incurs vastly higher serialization, memory, and network costs despite identical `activeSessions`.

### 13.2. Measuring Update Cost

A session rarely modified after login behaves very differently from one calling `setAttribute` several times per API request. Under all-to-all replication, high mutation frequency multiplies fan-out.

Analyze:

- Session updates/second.
- Serialized delta size.
- Target peer count.
- Replication network throughput.
- Serialization/deserialization CPU.
- HTTP request tail latency.
- State-transfer latency during node restarts.

### 13.3. Never Treat Replication as Unlimited Scale-Out

As node count rises, HTTP capacity isn't the only thing scaling: replica count, membership chatter, and startup/recovery work also scale. For very large systems, evaluate external session stores or reducing server-side state instead of stretching all-to-all across dozens of nodes.

## 14. Failover with `DeltaManager`: Expectations and Limits

Suppose 3 Tomcat nodes A/B/C run `/orders` with `DeltaManager`.

1. Client starts on A.
2. A creates a session and updates the cart.
3. State propagates to B/C via replication.
4. A crashes while the client sends its next request.
5. LB fails over to B or C.
6. If the replica is compatible and caught up, the session continues.
7. If the latest delta never arrived or replicas broke, the client sees stale state or loses the session.

### 14.1. Test Both Abrupt Node Loss and Controlled Shutdowns

- **Graceful shutdown/drain:** lets in-flight requests drain and replication finish.
- **Crash/power loss:** simulates a node vanishing with zero cleanup chance.
- **Network isolation:** node stays alive yet cannot reach peers.
- **Restart/join:** requires clean state transfer / catching up.

Testing only polite shutdowns is insufficient for evaluating HA against sudden process or host crashes.

### 14.2. Never Assume Every Replica Is Equally Fresh

With asynchronous delivery, if A sends an update and dies before peers process it, survivors hold older state. Apps must either tolerate slightly stale session UI state or commit critical state in transactional databases.

## 15. Failover with `BackupManager`: The Backup Path

Suppose A handles a session primarily and B is selected as its backup, while C does not hold a copy by default.

~~~text
A: primary S123
B: backup  S123
C: does not hold S123 by default
~~~

When A fails:

- `BackupManager` and cluster messaging locate/restore the session from its backup.
- The LB steers the next request to any healthy node per routing policy.
- Lookup/recovery paths are more intricate than every node already holding a copy.
- Test failover both when the request hits B and when it hits C, not just the lucky path.

### 15.1. Primary and Backup Failing Together

If A and B share a physical host, rack, availability zone, or correlated failure domain, having a backup fails to meet HA goals.

Track **backup placement across failure domains**, not just logical node counts.

### 15.2. Membership Changes

When a backup node leaves the cluster, a new backup must be assigned according to implementation and membership state. During that transition window, session protection levels can shift.

Measure backup recovery time and the survival rate of active sessions after nodes leave or join.

### 15.3. How Many Nodes Are Enough?

There is no universal node-count cutoff. With just two nodes, copy counts between all-to-all and primary–backup scarcely differ. As node counts grow, all-to-all costs climb while `BackupManager` adds operational complexity around backup/recovery mechanics.

Decide using performance and failover test evidence, not node count rules of thumb.

## 16. Session Consistency Under Concurrent Requests

Suppose a user opens two browser tabs:

~~~text
Tab 1 reads cart version 7
Tab 2 reads cart version 7

Tab 1 adds item A -> cart version 8
Tab 2 adds item B -> a different cart version 8

Final replicated state depends on execution order,
with no automatic guarantee both A and B survive
~~~

This is an **application-level lost update**, not solved completely by picking `DeltaManager` or `BackupManager`.

### 16.1. Avoid Overwriting Critical Business State Blindly

For shopping carts, checkout, access rights, or order state, use:

- Database transactions.
- Optimistic locking / version columns.
- Idempotency keys.
- Atomic operations on supporting stores.
- Business event logs when audit/replay is required.

Sessions should hold only a cart identifier or state recoverable from durable storage.

### 16.2. Do Not Mutate Sessions Arbitrarily from Background Threads

Schedulers/async tasks altering `HttpSession` outside the HTTP request lifecycle may bypass `ReplicationValve` detection. If background events must update state, model them via durable storage/events and test replication explicitly.

### 16.3. Do Not Confuse Session Replication with Shared Application Data

A `static ConcurrentHashMap` in JVM A will never appear automatically on B. Services, caches, scheduled jobs, and WebSocket subscriptions require their own HA strategies.

## 17. Replication Does Not Replace Other HA Layers

| Component | Automatically Replicated by Delta/Backup? | Design Solution Needed |
|---|---|---|
| Supported `HttpSession` attributes | Yes, per Manager/config/conditions | Proper session replication |
| Running JDBC transactions | No | DB transactions/retries/idempotency |
| Database records | No | Dedicated DB HA/replication |
| WARs and Context XML | No | Deployment automation |
| Local-disk file uploads | No | Shared/object storage |
| Static JVM maps/caches | No | Distributed cache/pub-sub if needed |
| WebSocket TCP connections | No | Client reconnect/resubscribe |
| Background schedulers | No | Leader election, distributed scheduling |
| In-flight HTTP requests | No | Client retries/idempotency, graceful draining |
| Auth secrets/keys | No | Centralized secret management |
| Reverse proxy/LB health | No | LB HA, health checks, and routing |

### 17.1. A WebSocket Is a Physical Connection

An open WebSocket on A breaks when A dies. `HttpSession` replication cannot move the socket to B.

Clients must reconnect, reauthenticate if needed, resubscribe, and recover event cursors via application protocols.

### 17.2. The Database Remains a Shared Single Point of Failure

Two Tomcats can replicate sessions flawlessly, yet if a single shared database goes down, business operations still fail. End-to-end HA must cover DBs, caches, message brokers, DNS, and LBs.

### 17.3. Sticky Sessions Are Not Durable Storage

Affinity keeps a user on the same healthy node. When that node dies, you need replicas/a shared store or must accept session loss. Never label a setup "clustered" just because the LB uses sticky cookies.

## 18. When Should You Choose `DeltaManager`?

`DeltaManager` is a strong candidate when:

1. **The cluster is small**, with few nodes and infrequent topology changes.
2. Sessions are **compact, `Serializable`, and relatively stable**.
3. Session update frequency is modest.
4. Memory and network have headroom for extra replicas.
5. You prefer a simple mental model where every node holds replicas.
6. A session-class compatibility plan exists across deployments.
7. Fault injection—not just health checks—has been tested.

Example: an internal portal with two Tomcat nodes and a few hundred sessions storing only user ID, role IDs, and UI preferences. All-to-all can be clean and simple, while still requiring measurements of serialization, session counts, and failover.

### 18.1. Signs to Re-Evaluate `DeltaManager`

- Adding nodes causes replication bandwidth to spike.
- Heap fills up with session replicas.
- Request p95 climbs under heavy session updates.
- Node restarts/state transfers take too long.
- Cluster membership churns frequently.
- Session object graphs grow large and brittle across WAR deployments.

At that point, investigate `BackupManager`, an external session store, or trimming session state instead of just throwing more heap at the JVM.

## 19. When Should You Choose `BackupManager`?

`BackupManager` is worth considering when:

- The cluster has many nodes where all-to-all becomes expensive.
- Session counts/update rates are high enough that fewer replicas save meaningful resources.
- Operators understand backup placement, membership shifts, and session recovery.
- Failover tests validate requests landing both on **the backup-holding node** and on **a non-backup node**.
- Primary and backup sit across proper failure domains.
- Telemetry monitors replication failures, member loss, and user session continuity.
- RPO/RTO targets fit in-memory replicas.

Example: a six-node Tomcat cluster with thousands of sessions mutating several times per minute. Keeping just primary + backup noticeably cuts replication cost compared to broadcasting to every node.

### 19.1. Do Not Pick `BackupManager` Based on Node Count Alone

If the app skips `HttpSession` or uses an external store, `BackupManager` adds complexity for zero gain.

In a 2-node cluster, replica counts are nearly identical under both managers, making operational simplicity and test reliability more decisive than memory savings.

### 19.2. No Guarantee If Primary and Backup Fail Together

A backup sharing a physical host/rack/availability zone with its primary can perish simultaneously. Backup placement must account for **failure domains**, not just JVM count.

## 20. When Should You Avoid Both?

| Condition | Design Direction to Consider |
|---|---|
| Stateless REST API without `HttpSession` | No session replication needed |
| State must survive cluster-wide restarts | Shared/durable session store |
| Continuously autoscaling cloud clusters | Stateless or external shared session model |
| Oversized or hard-to-serialize sessions | Shrink state; move business state to DB |
| Checkout/orders needing strict consistency | Database transactions, versioning, idempotency |
| Near-zero RPO for critical data | Durable storage/transaction architecture |
| Primarily WebSocket-driven app | Reconnect/subscription recovery |
| Untrusted/unprotected cluster network | Avoid exposing Tribes insecurely |
| Continuous mixed-version rollouts | Versioned schemas / externalized state |

### 20.1. External Session Stores Are Not Free

A shared store (such as Redis via a supported framework integration) decouples local sessions and eases scale-out, but adds a new dependency: store HA/replication, expiry semantics, schema compatibility, TLS/auth, latency, and capacity planning.

Never assume an external store always beats a Tomcat Manager; measure against your SLOs.

### 20.2. Statelessness Does Not Eliminate Security Concerns

Token-based authentication still requires expiration, revocation, key rotation, cookie/CSRF policies where applicable, and replay defense. Never issue uncontrolled long-lived tokens solely to dodge server-side sessions.

## 21. Scope Selection Matrix

| Criterion | `DeltaManager` | `BackupManager` | Stateless / Shared Store |
|---|---|---|---|
| Two nodes, small sessions | Often practical | Possible, limited benefit | Depends on design |
| Many nodes, high update rate | Fan-out can be costly | Worth evaluating | Worth evaluating |
| Large state | Discouraged | Still carries replica cost | Shrink state first |
| Frequent topology churn | Heavy state transfers | Backup reassignment needs testing | Often a better fit |
| Strict transactional consistency | Not guaranteed | Not guaranteed | Needs durable business storage |
| Mixed-version WAR rollouts | Needs `Serializable` compatibility | Needs `Serializable` compatibility | Needs schema compatibility |
| Untrusted replication network | Risky | Risky | Choose infra-supported security |
| Simple session failover only | Fits | Fits | Depends on SLO |
| HA for DB/files/WebSockets | Does not solve | Does not solve | Separate HA solutions required |

### 21.1. Decision Workflow

1. Inventory session attributes across all Contexts.
2. Measure session count, serialized size, and update rate.
3. Define acceptable session/last-update loss.
4. Define RPO, RTO, and post-failover capacity targets.
5. Map node counts and failure domains.
6. Evaluate LB routing/affinity/health checks.
7. Check internal networking, security, and Tomcat version support.
8. Run identical workload tests on `DeltaManager` and `BackupManager` where feasible.
9. Measure memory/network/latency, failover, and recovery.
10. Choose the simplest architecture meeting your goals.

Never choose solely from an architecture diagram or another team's benchmark.

## 22. Membership, Failure Detectors, and Network Partitions

A node can drop from cluster membership due to:

- Process or host crash.
- Network segmentation.
- Misconfigured firewalls or blocked multicast.
- Long GC pauses or CPU starvation.
- Receiver port conflicts.
- DNS/member discovery errors.
- Replication link latency or packet loss.

### 22.1. Partitions Can Leave Sessions Stale

~~~text
Partition A: Tomcat 1, Tomcat 2
Partition B: Tomcat 3, Tomcat 4

LB may keep routing requests to both groups
while replication messages cannot cross between them
~~~

Both groups can diverge with conflicting session versions. Tomcat `SimpleTcpCluster` does not automatically implement quorum/consensus to resolve split-brain scenarios.

### 22.2. Handling Partitions

- Mark degraded/partitioned nodes unhealthy per policy.
- Minimize split routing for the same user across partitioned groups.
- Collect Tribes membership/replication errors.
- Never commit critical business state solely through session state.
- Verify state consistency after network healing.
- Avoid simultaneous mass restarts that wipe all in-memory copies.

### 22.3. Failure-Domain-Aware Backup Placement

If surviving an entire zone outage is required, having primary and backup inside the same zone fails that requirement. Account for topology/routing and the discovery/reassignment behavior of your exact cluster implementation.

## 23. Rolling Deployments and `Serializable` Compatibility

A two-node rollout:

~~~text
T0: A(v1), B(v1)
T1: A(v2), B(v1)  => mixed-version window
T2: A(v2), B(v2)
~~~

A session created on v1 may be deserialized on v2 during failover. Incompatible classes/attributes trigger **`InvalidClassException`**, **`ClassNotFoundException`**, or silent state loss upon restoration.

### 23.1. Session Protection Rules

- Use compact session DTOs with explicit schema/versioning.
- Avoid storing ORM entities, framework contexts, and complex graphs.
- Test sessions created **before deployment** and accessed **after deployment**.
- Keep Context paths and cookie configs consistent.
- Verify auth keys/secrets and role logic.
- Test routing requests across mixed-version nodes.
- Keep database schemas compatible across rollback if needed.

### 23.2. Never Assume Rolling Deploys Are Always Zero-Session-Loss

If a release breaks session schema compatibility, plan explicitly:

- Versioned state migration.
- Drain and announce forced re-login.
- Shared session store with schema migration.
- Avoid incompatible mixed-version windows.
- Rollback policies that handle sessions already written by v2.

Tomcat clustering does not automatically translate Java objects across application versions.

## 24. Securing Replication and Serialization

Sessions can hold user identities, roles, and sensitive metadata. Since data travels between nodes, cluster channels are a security boundary.

### 24.1. Required Controls

- Isolated internal network with network ACLs/firewalls.
- Restrict Receiver/Membership access strictly to authorized members.
- Never expose Tribes ports to the Internet.
- Encryption/authentication policy aligned with version and topology.
- Regular Tomcat/JDK patching.
- Alerts on unknown members or anomalous replication traffic.
- Restricted access to logs and diagnostics.

**Public HTTPS does not automatically encrypt inter-node cluster traffic.** Verify Tomcat-to-Tomcat transport separately.

### 24.2. Serialization Is Not a Safe Public API

Receiving peers must trust only authenticated/controlled nodes. Never allow arbitrary clients to send Java serialized payloads to cluster receivers.

Avoid storing passwords, long-lived secrets, private keys, or unnecessary sensitive objects in sessions. Never log raw `JSESSIONID` or dump entire session attribute maps.

## 25. Monitoring and Alerting

| Group | Metrics / Events to Observe |
|---|---|
| Session Manager | Active, created, expired, rejected per Context |
| Membership | Member count, join/leave events, unreachable peers |
| Replication | Send/receive failures, queue latency/bytes where supported |
| JVM | Heap, GC, CPU, threads, classloader behavior |
| Application | HTTP 5xx, 401/re-logins, p95/p99 |
| LB | Node health, sticky routes, failover events |
| Business | Cart continuity, completed transactions |
| Deployment | Node WAR version, Context status, restart markers |

Tomcat JMX MBeans and attribute names vary by version and implementation. A Manager ObjectName may look like:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

Treat this as illustrative. Inspect MBeans directly on your target instance rather than hard-coding names.

### 25.1. Do Not Sum Replicas into User Counts

With `DeltaManager`, a single logical session lives on multiple JVMs; `BackupManager` also stores primary and backup copies. Summing `activeSessions` across all nodes does not equal online users.

Measure unique users through business telemetry or proper deduplication.

### 25.2. Actionable Alerts

- Member count drops unexpectedly → check network/JVM/deployments.
- Replication failures climb → inspect receiver/sender/logs.
- 401 spikes post-failover → check cookies/affinity/session recovery.
- Heap/network spikes after node join → inspect state transfer.
- Unexpected node WAR version → halt rollout and audit inventory.
- Synthetic session continuity test fails → examine failover trace and replica state.

Distinguish planned maintenance/deploy events from unexpected node loss to reduce alert fatigue.

## 26. Hands-On Setup and Verification Across Two Tomcat Nodes

Hypothetical staging environment:

~~~text
Tomcat A:
  host: node-a.internal.example
  Engine jvmRoute: node-a
  Context: /orders

Tomcat B:
  host: node-b.internal.example
  Engine jvmRoute: node-b
  Context: /orders

Load balancer:
  Public: https://staging.example.com/orders
  Health check: /orders/internal/health/ready
  Affinity: aligned with jvmRoute if selected
~~~

This topology is illustrative. Execute only on isolated networks and systems you are authorized to test.

### 26.1. Preflight

1. Two Tomcat JVMs run compatible versions and cluster configs.
2. Identical WAR and Context path on both nodes.
3. `web.xml` includes `<distributable/>`.
4. All required session attributes are `Serializable`.
5. `SimpleTcpCluster` and Tribes channel communicate between both nodes.
6. Choose **one** Manager consistently; test `DeltaManager` first.
7. Membership and Receiver ports permitted through firewalls.
8. LB health/affinity verified.
9. JMX/metrics/logs captured per Context and node.
10. Authorization to restart a staging node with a clear rollback path.

### 26.2. Staging-Only Session Probe Endpoint

Jakarta Servlet example (Tomcat 10.1+):

~~~java
package com.example.orders.testing;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.UUID;

@WebServlet("/internal/session-probe")
public class SessionProbeServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession();

        String probe = (String) session.getAttribute("probe");
        if (probe == null) {
            probe = UUID.randomUUID().toString();
            session.setAttribute("probe", probe);
        }

        String node = System.getProperty("node.label", "unknown");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(
            "node=" + node + ", probe=" + probe
        );
    }
}
~~~

This probe stores a `Serializable` `String` in the session and echoes test output. **Never deploy this unauthenticated endpoint to public production**; restrict it via network policy/auth and use synthetic data. It never outputs `JSESSIONID` or sensitive session attributes.

Set the `node.label` system property per staging runtime to identify nodes without confusing it with `Engine` `jvmRoute`.

### 26.3. Sending Requests Through the LB

From an authorized test machine using valid HTTPS certificates:

~~~bash
curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  https://staging.example.com/orders/internal/session-probe
~~~

Call multiple times and verify **`probe` stays constant** with the same cookie. The cookie jar holds a session credential; never commit it to a repository, never share it, and delete it securely afterward.

### 26.4. Verify Replication Before Stopping a Node

- Session created cleanly on the primary node.
- Channel membership shows healthy peers.
- Zero serialization/replication errors.
- Replica/backup state exists on peer per Manager mechanics.
- LB routes requests according to policy.
- Client reuses the same cookie without accidentally spawning a fresh session.

## 27. Fault Injection: Testing Failover and Recovery

Once a test session exists and cluster health is confirmed:

1. Identify which node currently serves the session.
2. Record session probe value, route, timestamp, and Manager metrics.
3. Abruptly stop that node in staging per the test plan.
4. Send the next request **with the same cookie** via the LB.
5. Verify the request fails over to a healthy node.
6. Verify whether the session probe survived per policy or was lost.
7. Record failure window, HTTP status, and **RTO**.
8. Inspect final state to estimate **session RPO**.
9. Wait for cluster membership to converge.
10. Restart the node and observe rejoin/state recovery.
11. Measure CPU, network, and memory during state transfer.
12. Re-run with `BackupManager` in **a separate test run**.

### 27.1. Mandatory Fault Scenarios to Exercise

| Scenario | `DeltaManager` | `BackupManager` |
|---|---|---|
| Primary crashes, peer healthy | Session replica can restore state | Backup/recovery path must succeed |
| Peer/backup dies before primary | Multiple replicas may still survive | Must verify backup reassignment |
| Primary and backup die together | Depends on remaining replicas | High risk of session loss |
| Node joins an active cluster | Observe state transfer | Observe backup/map rebuild |
| Network partition | Risk of stale/conflicting state | Risk of losing backup/recovery |
| Rolling WAR with changed classes | Deserialization compatibility | Deserialization compatibility |
| LB routes failover to arbitrary healthy node | Must hold valid replica | Must test backup lookup/recovery path |
| Large session attributes | Measure all-to-all traffic/heap | Measure primary+backup traffic/heap |

### 27.2. What Does Failover PASS Mean?

Not merely HTTP 200. All of these must hold:

- Request genuinely reaches a new node.
- Session identity/state matches the test contract.
- No unexpected blank session created.
- 401/re-login rate stays within policy.
- No critical business action lost or duplicated.
- LB and membership recover cleanly.
- Replication shows no lingering errors after node rejoin.
- RTO/RPO fall within approved targets.

### 27.3. Testing Under Load

A single-user failover test may pass, yet shifting 3,000 sessions simultaneously can spike p95, JDBC pools, and heap.

Run representative load failover tests:

- Pre-fault baseline.
- Kill one node.
- Measure RPS, 5xx, latency, and session continuity.
- Monitor surviving node capacity.
- Restore node and measure state transfer.
- Confirm return to baseline.

Treat fault-injection/load tests seriously: run only with authorization, capacity headroom, isolation, and an abort switch.

## 28. Benchmarking `DeltaManager` vs. `BackupManager` Properly

To compare using data, hold **workload and infrastructure identical**:

| Component | Must Match |
|---|---|
| Tomcat/JDK/WAR | Exact versions and checksums |
| Node count | Same count and placement |
| Session population | Same session count, sizes, and TTLs |
| Update frequency | Same `setAttribute`/`removeAttribute` rate |
| HTTP workload | Same request mix and auth/session flows |
| Database | Same dataset, schema, and limits |
| Network | Same latency/bandwidth |
| JVM | Same heap/GC/container quotas |
| LB | Same routing/health policy |
| Test generator | Same arrival profile and capacity |

Measure:

1. CPU per JVM.
2. Heap and post-GC baseline.
3. Inter-node network bytes/sec.
4. Session serialization/replication errors.
5. HTTP p95/p99 and 5xx rates.
6. Active sessions/replica counts where exposed.
7. Failover RTO/RPO.
8. State transfer/recovery speed on node rejoin.
9. Stability over multi-hour runs and repeated restarts.

### 28.1. Do Not Confuse Lower Network Traffic with Higher HA

`BackupManager` may reduce replication traffic, yet yield different RTO/RPO if failover requires locating backups or membership lags. Evaluate **performance and reliability together**.

### 28.2. Load Generator and Cache Pitfalls

A benchmark firing cached GETs without mutating sessions reveals nothing about Delta/Backup replication costs.

Include realistic `setAttribute` ratios, session creation/expiry, logouts, and state serialization. Conversely, do not manufacture artificially bloated sessions absent from production.

## 29. Clustering Troubleshooting Table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Session lost on failover | Replication disabled or delta missed | `web.xml` `distributable`, Manager, Tribes logs |
| Cluster sees only one member | Multicast/network/Receiver failure | Firewalls, discovery, ports, member lists |
| A healthy, B fails to restore session | Replica/backup absent or WAR incompatible | Backup placement, deserialization, context path |
| `NotSerializableException` logged | Non-`Serializable` session attribute | Stack traces and objects stored in sessions |
| `InvalidClassException` logged | Class schema/`serialVersionUID` mismatch | WAR/version inventory |
| `ClassNotFoundException` on restore | Receiving node missing class/library | WAR checksums, common/app classloaders |
| Object edited on A stays stale on B | Untracked in-place mutation | `setAttribute`, immutable DTOs, tests |
| RPS drops after adding nodes | Replication overhead or DB bottleneck | Session update rate, network, CPU/JDBC |
| Heap spikes after node joins | State transfer/copying replicas | Heap, active sessions, join timeline |
| Random 401 spikes | LB affinity or cookie policy | `jvmRoute`, sticky routing, cookie `Path`/`Domain` |
| Session ID route fails to update | `JvmRouteBinderValve`/LB mismatch | Valve, Engine route, `Set-Cookie` behavior |
| Backup fails to recover after member leaves | Backup map/reassignment bug | `BackupManager`/Tribes logs, failover drill |
| Network partition causes split state | Split cluster membership | Peers/network events, LB routing |
| High session counts on every node | Replica counts, not unique users | Manager metrics and topology |
| WebSockets drop after node restart | Sockets cannot be replicated | Reconnect/resubscribe logic |
| Checkout data wrong despite intact session | Business transactions lack HA | DB transactions/idempotency |
| Logged-out session stays open on other node | Revocation/replication/policy gap | Auth logic, invalidation propagation |
| Restarting Tomcat hides issue temporarily | Underlying memory/connection/state leak unfixed | Heap, JNDI, serialization logs |

### 29.1. Ordered Diagnostic Workflow

1. Identify affected nodes, `Host`, `Context`, and release versions.
2. Inspect LB routing, backend health, and cookie behavior.
3. Inspect cluster membership and Receiver/Sender connectivity.
4. Confirm Manager type and `web.xml` `distributable`.
5. Check `Serializable`/class compatibility.
6. Audit session create/update/remove/expire paths, especially `setAttribute`.
7. Check error logs and actual session counts per node.
8. Compare measured test RTO/RPO against targets.
9. Only then tune `channelSendOptions`, timeouts, or Manager strategy.

## 30. Production Deployment Checklist

- [ ] Defined availability targets, session RPO/RTO, and failover capacity.
- [ ] Confirmed `HttpSession` replication is genuinely needed.
- [ ] Session data kept compact, `Serializable`, and governed by a versioning policy.
- [ ] `web.xml` declares `distributable` where clustered sessions are required.
- [ ] No JDBC Connections, sockets, Threads, or huge object graphs stored in sessions.
- [ ] All nodes deploy compatible Contexts/WARs/class definitions.
- [ ] A single consistent Session Manager chosen per Context.
- [ ] All-to-all costs of `DeltaManager` understood.
- [ ] Backup placement/recovery behavior of `BackupManager` understood.
- [ ] Evaluated external stores or stateless alternatives where appropriate.
- [ ] Cluster membership and receivers restricted to trusted networks.
- [ ] Security controls cover replication traffic and serialization.
- [ ] Multicast/static membership tailored to actual infrastructure.
- [ ] Zero Receiver port conflicts; firewall rules verified.
- [ ] Unique Engine `jvmRoute` and matching LB affinity configured if used.
- [ ] `ReplicationValve`/`ClusterSessionListener` configured per cluster design.
- [ ] Tested `setAttribute`, `removeAttribute`, expiry, and logout.
- [ ] Tested concurrent requests on the same session and conflict handling.
- [ ] Tested primary crash, backup failure, and node restart/rejoin.
- [ ] Tested network partitions within environment capabilities.
- [ ] Tested `BackupManager` failover to a node not holding the replica by default.
- [ ] Measured serialization CPU, network bytes, heap, and HTTP p95.
- [ ] Tested session continuity across rolling deployments.
- [ ] Session replicas never treated as database transactions or durable storage.
- [ ] Replicated session metrics never misread as unique users.
- [ ] Dashboards/alerts monitor member loss, replication failures, and 401 spikes.
- [ ] Configuration and release rollback plans documented.
- [ ] Failover tests run under representative load with a kill switch.

## 31. Summary

**`DeltaManager`** and **`BackupManager`** are two session replication strategies in Apache Tomcat sharing the goal of keeping **`HttpSession`** usable when the original serving node stops.

1. **`DeltaManager`** replicates session state across participating peers in an all-to-all pattern; well-suited to consider for small clusters, though network and memory costs climb with node counts and session updates.
2. **`BackupManager`** targets one backup copy per session; it can lower replication fan-out in larger clusters, but demands managing more complex placement, recovery, and membership mechanics.
3. **Replication does not guarantee zero data loss or strong consistency.** Final updates can be lost if a primary dies at the wrong instant; concurrent requests still require business-level conflict handling.
4. **Applications must be genuinely distributable:** `Serializable` session attributes, Manager-tracked updates, compatible WARs, and no live resources inside `HttpSession`.
5. **LBs, `jvmRoute`, health checks, and networking** must align with the cluster; if a node fails over before a valid replica exists, sticky routing cannot resurrect missing state.
6. **Choices extend beyond these two Managers.** For stateless workloads, external session stores, durable business storage, and flexible scale-out needs, neither `DeltaManager` nor `BackupManager` may be needed at all.

The ultimate objective is not merely seeing multiple Tomcat JVMs on a dashboard, but **proving through failover testing that sessions remain intact, requests shift to healthy nodes within RTO/RPO budgets, and the system continues meeting business goals when a node fails**.
