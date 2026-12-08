# Instance-Loss Drills and Recovery Verification

In a multi-instance Apache Tomcat cluster, a node stopping, losing network connectivity, running out of memory, or being ejected from the load balancer **must not take down the entire Java website**. Yet "having two Tomcats" does not prove high availability: a request might still return HTTP 502 when a node dies; users might lose sessions or be forced to re-login; a payment might commit while the client never receives a response; or WebSockets might disconnect, reconnect, and fail to restore subscriptions.

This lesson belongs to the **Clustering and Availability** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module and focuses on **designing, safely executing, and evaluating an instance-loss drill**. It brings together Connectors, Servlet lifecycles, WAR deployments, session replication, JNDI/databases, TLS, reverse proxies, monitoring, and performance to verify that the service truly recovers—not merely that a Java process restarted.

The lesson assumes **Tomcat 11.0.x** behind a reverse proxy/load balancer with at least two instances running the same application. Execution on VMs, containers, or Kubernetes differs; every section highlights the distinction between **abrupt crash** and **controlled graceful drain**.

**Safety principle:** run fault injection only on **authorized, managed staging/lab environments** with explicit goals, scope, owners, abort conditions, and rollbacks. In production, execute drills only after change approval and blast-radius review. Never turn `kill`, network-fault, or Pod-deletion examples into ad-hoc commands against live hosts.

## 1. Drill Objective: Service Recovery, Not Just Node Recovery

### 1.1. Four Questions to Answer

1. **Detection:** How soon after instance A is lost does the system recognize it can no longer safely serve traffic?
2. **Failover:** Once A leaves the pool, do new requests route to B and return valid responses?
3. **Continuity:** How are sessions, business state, and long-lived connections affected?
4. **Recovery:** When A or a replacement returns, does the cluster settle cleanly with enough capacity and zero new errors?

Merely watching a health check flip from red to green leaves the last three questions unanswered.

### 1.2. "Instance Down" Means Many Things

| Event | What May Still Work | What May Be Lost |
|---|---|---|
| Tomcat process killed | Peer nodes, LB, database | Unreplicated in-memory sessions, in-flight requests, sockets |
| OS host down | Nodes on other hosts | All Tomcats/JVMs on host, local disk state |
| Normal Pod termination | Healthy peer Pods | Open connections if draining is inadequate |
| Network partition | Process/JVM keeps running | LB→node or node→DB/cluster replication |
| Connector stops accepting | JVM and background threads | New HTTP requests on the port |
| Long JVM stop-the-world GC | Process stays alive | Response deadlines, LB health timeouts |
| Broken deployment | Process still listens on port | Context/Servlet routes unready |
| DB unavailable | Tomcat and LB look healthy | DB-dependent business operations |
| Control plane outage | Data plane keeps serving | Pod creation, routing updates, reconciliation |

A drill must specify the exact **failure mode** rather than loosely saying "shut down a node."

### 1.3. Scope of This Lesson

The focus is HA and recovery for **Tomcat web applications**. A Tomcat cluster does not automatically provide high availability for databases, brokers, object storage, DNS, TLS certificates, gateways, or control planes. Include dependencies in your diagrams and map out **single points of failure (SPOFs)**.

## 2. Reference Architecture and Failure Domains

### 2.1. Two-Instance Cluster

```mermaid
flowchart TB
    U[Client / Synthetic probe] --> L[HTTPS Load balancer]
    L -->|HTTP traffic| A[Tomcat A - orders.war]
    L -->|HTTP traffic| B[Tomcat B - orders.war]
    A <-->|Session replication if enabled| B
    A --> D[(Database / durable store)]
    B --> D
    A --> M[Metrics / logs / tracing]
    B --> M
    L --> M
```

In this diagram, B can serve traffic when A vanishes. Yet if a single LB or single DB fails, the service still suffers an outage. **Clustering does not mean every component is redundant.**

### 2.2. Are Two Nodes Enough?

Two instances are the minimum lab setup for testing failover. For production, check:

- Do both nodes sit on distinct **hosts/zones**?
- If both Pods land on one node, losing that node kills both.
- Is the LB redundant and zone-distributed?
- Does the database support failover with proper connection retries?
- Does the session store or cluster network have an SPOF?
- Are **quorum and capacity** sufficient with one node remaining?
- Can autoscaling replace an instance before the survivor saturates?

An active-active three-node cluster across three failure domains offers very different resilience from two processes on a single VM, even though both get called a "cluster."

### 2.3. Tomcat Clustering vs. Load Balancing

- **Load balancing:** decides which node receives an HTTP request, usually performed by the LB/proxy.
- **Tomcat clustering:** depending on config, exchanges session state, membership, or WARs; it is **not a reverse proxy**.
- **Session affinity/stickiness:** tries to steer follow-up HTTP requests from one client to the same node.
- **Failover:** shifts requests to a healthy node when the old node becomes unusable.
- **Recovery:** restores serving state and capacity while confirming zero business corruption.

An LB without session replication can still give **stateless APIs** HA; conversely, if session replication works while the LB fails to eject a dead node, users still hit 502s/timeouts.

### 2.4. Alternative Architectures

| State Model | When a Node Dies | What Must Be Drilled? |
|---|---|---|
| Stateless JWT/API | Other nodes verify tokens identically | Routing, key/config parity, business idempotency |
| Sticky + local `HttpSession` | Sessions pinned to dead node are lost | Is re-login acceptable? UX impact? |
| Sticky + replicated `HttpSession` | Backup can take over session | Attribute distribution, replication timing, races |
| Shared external session store | Other nodes read sessions from store | Store HA, TTLs, serialization, latency |
| Database-backed business state | Business transactions live outside JVM | Atomicity, transaction outcomes, retries |
| Long-lived WebSocket/SSE | Existing socket breaks | Reconnect, replay, subscriptions |
| Local uploaded files/caches | Data may exist only on node A | Object storage / shared data / rehydration |

Never pick "Tomcat Cluster" just because a tutorial showed `SimpleTcpCluster`. State architecture must flow from product requirements.

## 3. RTO, RPO, and Success Criteria

### 3.1. RTO: How Long Until Service Returns?

**Recovery Time Objective (RTO)** is the maximum target time for a service to recover after an outage under organizational agreements.

Practical measurement breakdown:

```text
t0: Fault occurs; node A stops serving
t1: LB detects A is unhealthy
t2: LB stops picking A for new requests
t3: First successful request via B
t4: Service returns to sustained success/latency targets
t5: Capacity headroom restored after scaling/replacement
```

**Never equate `t3 - t0` with every definition of RTO.** Experience SLOs often measure from `t0` to `t4` (sustained stability) while separately reporting detection `t1 - t0`, rerouting `t2 - t1`, and warm-up/recovery `t4 - t3`. Agree on start/end timestamps before running the drill.

### 3.2. RPO: How Much State Can Be Lost?

**Recovery Point Objective (RPO)** defines tolerable data loss, usually measured by time window or recent update generation:

- For business transactions committed to a durable DB, RPO can approach 0 for that transaction if DB replication/commit guarantees match.
- For **asynchronous** session replication, updates not yet transmitted to backup when A dies can be lost.
- For WebSocket event delivery, express RPO via **event offsets/replay gaps** or dropped message counts, not just "lost 10 seconds."
- For rebuildable caches, losing cached entries may not count as business data loss.

**Never infer `RPO=0` simply because session replication is enabled.** Account for timing, ACKs, serialization, attribute versions, DB durability, and consumer semantics.

### 3.3. SLIs During a Drill

| Metric | Where Measured | Meaning |
|---|---|---|
| Public 5xx/502/503/504 ratio | Edge/LB | What errors real users experience |
| Request success ratio | Synthetic/API probes | Valid status codes and response bodies |
| p95/p99 end-to-end latency | Edge/client | Timeouts, queueing, or cold warm-up? |
| Consecutive failing probes | Synthetic monitor | Total outage window |
| Failover detection time | LB events/logs | How fast health checks react |
| Session continuity | Client cookie + session marker | Does state survive node switch? |
| In-flight completion/abort rate | Proxy/app traces | What happens to running requests |
| Business transaction correctness | DB/outbox/audit | Silent commits or duplicates? |
| Reconnect/replay gap | WebSocket/SSE clients | Were critical events preserved? |
| Surviving-node saturation | Tomcat JMX/OS | Thread/DB pool/GC/headroom usage |
| Time to stable capacity | Orchestrator + SLIs | Cluster spare capacity restored |

### 3.4. Setting Verifiable Targets

**Lab** example:

```text
Fault: crash Tomcat A, 2-node active-active
Load: 100 HTTP RPS, 20% stateful clients
Target:
  - Detection & removal within 15 seconds
  - Normal API GET success >= 99% over entire drill window
  - Stable p95 <= 400 ms within 30 seconds after removal
  - No duplicated committed orders
  - Replicated-session marker preserved for successful replicas
  - New/recovered instance ready within 120 seconds
Abort:
  - Public 5xx > 10% for > 30 seconds
  - DB pool exhaustion / uncontrolled retry storm
  - Unexpected traffic impact outside lab
```

These are **hypothetical SLOs and thresholds**, not defaults or universal Tomcat recommendations. Production SLOs must stem from product requirements and capacity planning.

## 4. Prerequisites Before Breaking an Instance

### 4.1. Baseline and Recovery Path Required

- At least two instances serving compatible application versions/capabilities.
- Node B is healthy and **capable of carrying projected load after losing A**.
- Load balancer has active health checks and inspectable/auditable routes.
- Explicit authorization and an assigned incident owner.
- Dashboards, correlation IDs, and synchronized clocks across nodes.
- Approved release artifacts, config backups, restart tools, and rollback procedures.
- DB snapshots/backups or isolated test data when drills write data.
- Bounded traffic/fault scope, test accounts, and abort controls.
- A way to verify the fault **actually hit node A**.

### 4.2. Know Where Every Piece of State Lives

Build an inventory:

```text
Session:
  - Local only / replicated / external session store?
  - Timeout? Serializable attributes? Encryption?
Authentication:
  - Shared signing keys? CSRF tokens? Login state?
Application:
  - Static caches, scheduled tasks, background consumers?
Database:
  - Primary/replica? Transaction isolation? Idempotency?
Storage:
  - Local file uploads? Temp files? Shared object storage?
Messaging:
  - Durable offsets / replay / acknowledgments?
Network:
  - TLS termination? LB detection/health? Sticky routing?
```

If you do not know whether a data source is local or shared, **never promise session or business state will survive** an instance loss.

### 4.3. Use Test Accounts, Not Real Users

Create clearly tagged test accounts/sessions and fake orders. Never replay production tokens or inject faults into third-party systems. When testing POST/payment flows, use a payment provider sandbox and fixed idempotency keys.

### 4.4. Time Synchronization and Event Markers

Sub-10-second RTO measurements require synchronized clocks or NTP:

```text
2026-11-28T10:00:00Z drill-start
2026-11-28T10:00:05Z fault-injected node=tomcat-a
2026-11-28T10:00:12Z lb-marked-unhealthy
2026-11-28T10:00:13Z first-success-node-b
2026-11-28T10:00:28Z stable-threshold-reached
```

Example timestamps only. If client, proxy, and Tomcat clocks drift, cross-log timestamps mislead; use monotonic clocks inside the probe process for duration math whenever possible.

## 5. Health Checks: Alive, Ready, and Serving Business Logic

### 5.1. Liveness Is Not Readiness

- **Liveness:** Is the process/component running or needing a restart?
- **Readiness:** Should the instance receive **new traffic** right now?
- **Startup:** Have initialization, deployment, and warm-up finished?
- **Synthetic business:** Can users actually complete a meaningful action?

An open TCP port 8080 does not prove Context `/orders` deployed or required DBs are reachable. An HTTP 200 on `/health/live` does not prove ordering endpoints work.

### 5.2. Lab Endpoint Contract

```text
GET /orders/_health/live
  200 while app lifecycle process remains active

GET /orders/_health/ready
  200 when app initialized and ready for new requests
  503 while draining or when critical dependency unavailable

GET /orders/_lab/node
  200 returning controlled instanceId, releaseId, timestamp

POST/GET /orders/_lab/session
  sets/reads HttpSession marker under test account
```

These endpoints **must be implemented by the application**—Tomcat does not ship them. Secure diagnostic endpoints; never leak environment secrets, internal host IPs, or session IDs. Readiness should avoid running heavy SQL or probing every downstream synchronously per poll, as cascading failures can drop all nodes from the LB at once.

### 5.3. The Shared-DB Readiness Trap

If both A and B return 503 on readiness when the DB slows down for a few seconds, the LB can drop every node even while apps could still serve cached/read-only endpoints. Define which dependencies are **hard requirements** for traffic; separate partial readiness/degraded modes where architecture permits.

### 5.4. Health Flapping and Hysteresis

An LB typically marks a node unhealthy after N failed checks and healthy after M successes. Too-short timeouts eject nodes on brief GC pauses; too-long timeouts keep sending users into dead nodes.

Record exact parameters during drills:

```text
health interval
health connect timeout / response timeout
fall / rise thresholds
healthy node weight / retry strategy
discovery propagation delay
first successful response after failover
```

These parameters differ across HAProxy, Nginx, cloud LBs, Kubernetes, and product versions.

## 6. Load Balancer and Request Routing After A Drops

### 6.1. Rerouting Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    C->>L: GET /orders (before failure)
    L->>A: Forward
    A-->>L: HTTP 200
    L-->>C: HTTP 200
    Note over A: Instance A crashes
    L->>A: Health probe
    A--xL: Timeout / connection refused
    Note over L: Mark A unhealthy after threshold
    C->>L: GET /orders (after removal)
    L->>B: Forward
    B-->>L: HTTP 200
    L-->>C: HTTP 200
```

Before the LB removes A from the pool, some requests will suffer connection resets or timeouts; the exact count depends on health intervals, connection reuse, in-flight requests, and retry rules. Never promise "zero errors" during sudden crashes without matching architecture and evidence.

### 6.2. Active vs. Passive Checks

**Active health checks:** the LB periodically polls a health endpoint. **Passive checks:** the LB evaluates failures on live traffic (failed connects, timeouts, status codes per policy).

HAProxy supports active HTTP checks out of the box; open-source Nginx provides passive upstream failure handling via `max_fails`/`fail_timeout`, while active checks depend on build/distribution/config. Never assume every "upstream" block runs active readiness probes.

### 6.3. Staging HAProxy Example with Active Checks

```haproxy
backend tomcat_orders
    mode http
    balance roundrobin

    option httpchk
    http-check send meth GET uri /orders/_health/ready ver HTTP/1.1 hdr Host orders.example.test
    http-check expect status 200

    default-server inter 2s fall 2 rise 3
    server tomcat_a 10.0.2.11:8080 check
    server tomcat_b 10.0.2.12:8080 check
```

This is a **backend fragment**, not a complete HAProxy config. Verify exact parameters, syntax, and behavior against your running HAProxy version. Keep health/metrics endpoints protected per policy. Both servers must expose identical Contexts; never point Tomcat health checks at a CDN-cached public URL.

### 6.4. Failover Is Not Retry

Routing **new** requests to B is one thing; retrying a request already dispatched to A is quite another.

- Safe GET/HEAD requests may be retried in certain failure states after evaluating response progress.
- POST/PATCH/payment/checkout requests may have committed on A before the response got lost. Automatic retries can cause **duplicate business transactions**.
- Once a proxy starts streaming response headers/body to the client, it generally cannot seamlessly "finish the rest of the body" from B.

NGINX `proxy_next_upstream` governs retry conditions; per documentation, non-idempotent methods are not retried after sending upstream unless explicitly permitted. **Never turn on `non_idempotent` carelessly** just to hide 502s.

### 6.5. Sticky Sessions Must Override Dead Nodes

If the LB uses sticky cookies/routes, after A dies it must **override affinity** and send requests to B. Affinity policies must never pin clients to an unhealthy node. After rerouting, verify whether session state actually exists on B.

Do not confuse HAProxy/Nginx sticky cookies with Tomcat's `JSESSIONID`; route suffixes and LB-issued cookies may be completely separate mechanisms.

## 7. Session Failover: Tomcat Replication, Shared Store, or Lost Sessions

### 7.1. When Sessions Live Only in Local Memory

The client holds a `JSESSIONID` cookie created by A. When A dies, B lacks A's local memory. Requests to B spawn a new session or appear unauthenticated, depending on the app.

That is not an LB bug; it is a **state architecture that does not preserve failover continuity**. Stateless JWT APIs handle auth differently; session-backed JSP/Servlet apps must be tested explicitly.

### 7.2. What Does Tomcat Provide?

In Tomcat 11, `SimpleTcpCluster` uses Apache Tribes for cluster messaging and can replicate `HttpSession`:

- **`DeltaManager`:** all-to-all replication suitable for small clusters; Tomcat docs warn all-to-all degrades past roughly four nodes and can replicate to nodes lacking the Context.
- **`BackupManager`:** replicates to one backup node running the application, reducing overhead in larger clusters.
- **Shared session store:** implemented via external session providers or compatible persistence Managers; requires verifying store consistency and HA.

**Tomcat clustering does not replicate JVM heap, local files, thread states, live sockets, WebSocket connections, or database transactions.**

### 7.3. Prerequisites for Tomcat In-Memory Replication

Per the Cluster How-To:

1. `<Cluster>` configured under `Engine` or `Host` in `server.xml`.
2. WAR declares `<distributable/>` in its deployment descriptor for session replication.
3. Session attributes implement `java.io.Serializable`.
4. Membership/receiver/network/ports properly allow cluster nodes to see one another.
5. LB sticky sessions configured appropriately.
6. Nodes run compatible WARs/configs; `DeltaManager` prefers homogeneous deployments.
7. Clocks synchronized across nodes.
8. Cluster network is **trusted/private** with traffic security controls.

### 7.4. Conceptual Configuration

In `WEB-INF/web.xml` (packaged in the app):

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
```

In `server.xml`, under `Engine` or `Host`:

```xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"/>
```

This is an **illustrative quick-start**: `SimpleTcpCluster` defaults to `DeltaManager` and default membership/transport/replication settings. Never push it to production without checking network security, bind addresses, membership routing, port collisions, session serialization, and replication overhead.

### 7.5. Replication Triggers and "Dirty State"

Tomcat's Cluster How-To explains that `ReplicationValve` triggers replication at **request end**. Changes usually must go through `setAttribute`/`removeAttribute` so the container detects the session changed.

Error-prone example:

```java
List<String> items = (List<String>) session.getAttribute("cart");
items.add("book");  // Mutate object in place; replication may not detect.
```

Safer pattern:

```java
List<String> existing =
        (List<String>) session.getAttribute("cart");
List<String> updated = new ArrayList<>(
        existing == null ? List.of() : existing);
updated.add("book");
session.setAttribute("cart", (Serializable) updated);
```

This is illustrative only—use real imports and typed DTOs; every object in the graph must be serializable and schema-compatible. Storing DB connections, `HttpServletRequest`, `Thread`, or non-serializable lambdas breaks replication.

### 7.6. Replication Does Not Mean Transactional Durability

Tomcat Cluster supports asynchronous or synchronous message sending with differing ACK semantics.

- **Asynchronous:** requests can return before backups receive session deltas; crashes in this window leave replicas stale.
- **Synchronous with ACK:** improves confidence messages arrived per channel contract, at the cost of latency, while still **not replacing database transactions** or proving end-to-end exactly-once semantics.
- **Partition:** if A and B lose replication connectivity, updates diverge even while A still returns HTTP 200.

Therefore test **actual session RPO** and business consistency rather than trusting the label "sync."

## 8. Sticky Routing, `jvmRoute`, and Session Takeover

### 8.1. What Is `jvmRoute`?

Each Tomcat `Engine` can specify its own `jvmRoute`:

```xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Full Host / Cluster / Realm config here -->
</Engine>
```

With balancers like `mod_jk`, the `JSESSIONID` route suffix tells the proxy which node primarily owns the session. Route IDs must be unique and match LB worker definitions.

### 8.2. A Route Cookie Does Not Create Replication

Example:

```text
JSESSIONID=9ABCD...nodeA
```

If `nodeA` dies, B may receive rerouted traffic from the LB. Yet **a cookie alone does not put session attributes onto B**. Session continuity requires backup/shared state and compatible app deployments.

### 8.3. `JvmRouteBinderValve`

Tomcat provides `org.apache.catalina.ha.session.JvmRouteBinderValve` to rewrite the session ID route when a backup node takes over requests originally bound for a dead node, especially in `mod_jk` setups. Matching cluster/LB configuration may be required.

Never enable this Valve thinking it "cures all 502s" or turns an unreplicated session into a replicated one.

### 8.4. Verify Session Contents, Not Just the Login Page

During failover drills:

1. Log in a test user.
2. Write a unique session marker.
3. Confirm the response came from node A.
4. Finish the request and wait for the measured replication interval (if async).
5. Make A unavailable.
6. Resend with **the same cookie** through the public LB.
7. Verify B returns the exact marker and authorization role.
8. Verify cookies/routes update properly if required by the topology.
9. Confirm the old session does not stay active simultaneously on two split nodes causing conflicts.

An HTTP 200 on the login page is not enough. Verify **actual user state** and uninterrupted authorization.

## 9. Replication Infrastructure and Consistency

### 9.1. Cluster Networking

Tomcat `SimpleTcpCluster`/Tribes typically consists of:

```text
Cluster
├── Manager: DeltaManager / BackupManager
├── Channel
│   ├── Membership
│   ├── Receiver
│   ├── Sender
│   └── Interceptors
└── Valves: ReplicationValve, ... 
```

Quick-start docs use defaults like multicast membership and TCP receiver ports. **Never copy default multicast IPs/ports into Kubernetes or cloud networks assuming discovery/replication will work.** Overlay networks commonly block multicast; use verified discovery/membership mechanisms instead.

### 9.2. Securing the Replication Path

Cluster messages carry **serialized session attributes containing sensitive data**. Tomcat docs require cluster networks to be trusted/private—via isolated LANs, VPNs, IPsec, or architectural transport protection.

Never expose Apache Tribes membership/receiver ports publicly. Note that Tomcat 11 warns `EncryptInterceptor` is deprecated; do not rely on old cluster encryption snippets as a substitute for network isolation. Protect secrets and session data under current security standards.

### 9.3. Cluster Membership and LB Membership Are Two Separate Systems

A node may:

- Be marked healthy by the LB while its replication channel is disconnected.
- See peers in Tribes while its HTTP Context is not yet ready.
- Accept normal HTTP requests while backups lack its sessions.
- Hold sessions on a backup while the LB refuses to route traffic there.

Drills must record **both** membership lists alongside replication delay/error counts; never treat "joined cluster" as sufficient proof.

### 9.4. A Node Dying Mid-Replication

Suppose A receives a POST updating `HttpSession.cart` and then dies:

```text
Client -> A: POST /cart (add item)
A -> database?           (if any)
A -> Session.setAttribute("cart", updated)
A -> replication enqueue/send (async or sync)
A -> Client: 200?
A crashes
Client -> B: GET /cart
```

Ordering above is illustrative. Tests must inspect which cart version B sees alongside HTTP/DB outcomes; under async replication, the cart may look stale. Never equate "`setAttribute` succeeded" with "B durably received the state."

### 9.5. Session Serialization Compatibility Across Deployments

If A and B run WARs with differing serialized attribute schemas (`serialVersionUID`, class names, enums, fields), deserialization or business logic can break on failover.

During rolling deployments, maintain backward/forward compatible DTO/session schemas or migration paths. If compatibility is impossible, isolate session versions or accept announced re-logins while measuring impact.

## 10. Drill Matrix: Don't Test Only One Stop Command

### 10.1. Minimum Scenarios

| Code | Fault Injected | Failure Type | Expectation | Specific Risk |
|---|---|---|---|---|
| F1 | Mark A not ready, wait drain, stop | Planned failover | Most requests complete | Drain / sticky route shifting |
| F2 | Kill process A immediately in lab | Hard crash | B absorbs new requests | In-flight loss, async replication gap |
| F3 | Block LB→A while A stays running | Ingress network partition | LB drops A | A may still write DB / consume resources |
| F4 | Block A→replication peers, keep HTTP | Cluster state partition | Replication failure alert | Session split / stale state |
| F5 | Suspend/throttle JVM A in lab | Slow/hung instance | Readiness/timeouts trigger | GC pause vs. false-positive ejection |
| F6 | Context A fails undeploy/redeploy | App-level failure | Real health endpoint returns not-ready | Port/JVM still looks healthy |
| F7 | Pod A graceful termination | Orchestrated rollout | Terminating endpoint stops getting new traffic | Grace period / callback timing |
| F8 | Node A OOMKilled | Resource exhaustion | B keeps serving | Restart loops and warm-up storms |
| F9 | A recovers while B runs hot | Recovery/rejoin | Zero load spikes | Cold caches, premature readiness |
| F10 | Both nodes lose a shared dependency | Shared SPOF | Clear degraded policy | Neither node can serve business logic |

Do not run every scenario in a single session. Start with F1/F2 in staging, verify observability and rollbacks, then expand based on actual risk.

### 10.2. Define Blast Radius Clearly

Example:

```text
Environment: staging-cluster-01
Namespace/service: orders-staging
Fault target: Tomcat A only
Time window: 10:00-10:20 UTC
Fault duration: <= 60 seconds
No production routes and no shared production database
Abort on edge 5xx spike > 10% over 30 seconds
Recovery owner: platform on-call
Application owner: backend team
Evidence: LB logs, metrics, traces, session test results
```

Values are hypothetical, not schedules or limits for real systems. If a lab shares a DB with production workloads, isolate it first or do not authorize fault testing there.

### 10.3. Break Drills into Distinct Phases

1. **Prepare:** inventory, baseline, permissions, monitoring, and rollback.
2. **Arm:** synthetic probes and correlation IDs running.
3. **Inject:** trigger one selected fault on the exact target.
4. **Observe:** do not tweak unrelated timeouts mid-drill to hide errors.
5. **Restore:** recover A or launch a replacement.
6. **Verify:** traffic, sessions, business data, WebSockets, and metrics.
7. **Record:** timeline, observed vs. targets, and action items.

Each phase requires explicit confirmation; if the fault missed its target node, mark the **test invalid** rather than recording PASS.

## 11. Graceful Drain Scenario Before Stopping Tomcat

### 11.1. Standard Sequence

```mermaid
sequenceDiagram
    participant O as Operator
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    O->>L: Disable NEW traffic to A
    L-->>O: A draining
    Note over A: Complete in-flight requests
    O->>A: Stop Context / shutdown after deadline
    A-->>O: Shutdown complete
    L->>B: Send new requests
    B-->>L: HTTP 200
    O->>L: Observe SLI and sessions
```

Order matters: **pull the node out of new routing before stopping it**; reversing this causes 502s/connection resets while Connectors close under live traffic. Long-lived requests/WS/SSE need separate handling since they may not finish before the deadline.

### 11.2. What Is an In-Flight Request?

A request already inside A may be:

- Waiting on a JDBC connection pool.
- Committing a transaction.
- Reading a file upload.
- Streaming a large response.
- Waiting on Servlet async completion.
- Holding an SSE/WebSocket connection.
- Calling a downstream payment/queue API.

During draining, enforce a **time bound** and stop accepting uncontrolled new business work. Do not wait forever for WebSockets whose lifetimes can span hours.

### 11.3. Tomcat Connectors and Shutdown

Tomcat supports lifecycle stops for Connectors and Servlet Contexts, yet end-to-end draining depends on the LB, container runtime, application, and timeouts. Never assume `catalina.sh stop` handles LB deregistration, session replay, and WebSocket migration automatically.

Applications should implement lifecycle callbacks like `ServletContextListener.contextDestroyed()`, stop background executors/consumers, and let running tasks finish within a deadline. If the JVM receives `SIGKILL`, those callbacks **are not guaranteed to run**.

### 11.4. PASS Criteria for Graceful Draining

- LB stops sending **new requests** to A once A is confirmed draining.
- In-flight requests on A complete or fail cleanly per policy and are tracked.
- No unexpected burst of 502/504s during the window.
- Session continuity/migration matches the state architecture.
- A exits within the deadline with no lingering zombie processes.
- B remains below CPU, busy thread, DB pool, and memory thresholds.
- When A returns, readiness turns green only after Context/app dependencies are ready.

If A hangs indefinitely due to open WebSockets, mark the drain deadline FAIL even if HTTP users saw zero 5xxs.

## 12. Abrupt Crash Scenario for Tomcat A

### 12.1. Unlike Graceful Drains

In a crash, there is zero preparation window:

```text
At t0: A was healthy and serving
At t0+: A process gone abruptly
In-flight connections to A reset, timeout or fail
LB learns via check/connect failures
New requests go to B after failover
Session/app state may be missing on B
```

**Never promise in-flight requests on A will "continue on B."** B can receive a retry or new request, but has none of A's JVM stack or Servlet execution state.

### 12.2. Safer Fault Injection Than Live Production Experiments

In a dedicated lab VM, operators may terminate a verified PID, or the orchestrator may simulate termination. **Illustrative example—do not run blindly:**

```bash
# Isolated lab VM only; verify exact PID and ensure no shared JVM with other apps.
# kill -9 <TOMCAT_PID>
```

Never paste `kill -9` into a production shell calling it "chaos engineering." It aborts active transactions, wipes in-memory sessions, and bypasses cleanup.

In Kubernetes, normal Pod deletion with a grace period **is not equivalent to `SIGKILL`**; testing hard crashes requires explicit fault mechanisms and distinct reporting.

### 12.3. Measuring Client "Blackout Time"

A synthetic probe can send a lightweight request every 0.5–1 second and record:

```text
monotonic_elapsed_ms, wall_timestamp, status, total_ms,
target_node_if_known, error_type, request_id
```

Never rely on a single post-crash check. Measure how many requests failed **before the LB removed A**, the 502/504 ratio, time from `t0` to sustained success, and error budget consumed.

### 12.4. Confirming the Fault Actually Hit

- Process A genuinely stopped or became unreachable from the LB.
- LB logs recorded A failing/unhealthy.
- Node B stayed healthy.
- Post-failover sample requests hit B, not a CDN cache returning 200.
- No twin instance named A confused the test target.
- If A wasn't receiving traffic beforehand, the drill does not prove failover.

A classic pitfall: the LB had A at `weight=0`, an operator killed A, and reported "zero-downtime failover." **That test is invalid.**

## 13. Practicing Session Continuity with a Cookie Jar

### 13.1. Lab Endpoints to Provide

Example test app endpoints (implemented by you):

```text
GET /orders/_lab/node
  -> {"node":"tomcat-a","release":"r12"}

POST /orders/_lab/session/marker?value=drill-123
  -> set HttpSession attribute "drillMarker" = "drill-123"
  -> {"node":"tomcat-a","marker":"drill-123"}

GET /orders/_lab/session/marker
  -> {"node":"tomcat-b","marker":"drill-123"}
```

Never treat test markers as secrets; secure the endpoints and enable them only in staging. Never expose raw `JSESSIONID` or secrets in responses. Both methods share the same `HttpSession`.

### 13.2. Preserving Cookies with `curl`

```bash
BASE="https://staging.orders.example.test"
COOKIE_JAR="./staging-session-cookie.txt"

# Initialize marker; LB may route this request to A.
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  --request POST "$BASE/orders/_lab/session/marker?value=drill-123"

# Read back before fault injection to establish baseline.
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  "$BASE/orders/_lab/session/marker"
```

**Never** commit this cookie jar into Git, tickets, or public logs; the file holds a valid session cookie. Generate it with a lab account and delete it securely post-drill.

### 13.3. How to Force Initial Marker Placement on Node A?

If the LB uses stickiness, confirm placement via the `node` field and repeated requests. In a lab, operators can temporarily pin a **test-only account** or dedicated route to A. Never spoof `Host` headers or bypass TLS directly to private nodes unless you understand reverse proxy auth/routing and are authorized.

For realistic failover verification, clients should call through the **public/staging LB endpoint**, not directly to B, so routing and session logic are both exercised.

### 13.4. Trigger A's Failure and Re-Read Using the Same Cookie

Once A has saved the marker and replication has completed per test design:

```bash
# Fault injection executed separately by the operator per runbook.
# After A becomes unavailable, keep the same cookie jar:
curl --fail-with-body --silent --show-error \
  --cookie-jar "$COOKIE_JAR" --cookie "$COOKIE_JAR" \
  "$BASE/orders/_lab/session/marker"
```

PASS requires verifying **all** of:

- Response came from B, not a proxy cache or a restarted A.
- Marker still equals `drill-123`.
- Test user retains matching roles and valid CSRF/auth state.
- No silent creation of a brand-new session masked by the test.
- Zero duplicate business side effects.

HTTP 200 and a cookie named `JSESSIONID` are weak checks—they do not prove continuity.

### 13.5. Deliberately Testing Replication Races

Run two test styles:

- **Quiesced:** after posting the marker, wait long enough for replication to settle before killing A. Measures failover when state is backed up.
- **Crash immediately:** kill A right near the response/replication boundary using a timestamped harness. Reveals the state-loss window.

Never equate a passing quiesced test with `RPO=0` under real crashes. If sync ACK is enabled, test real ACK semantics, cluster membership, and replica freshness.

## 14. In-Flight Transactions and Idempotency During Instance Loss

### 14.1. The Classic Nightmare: Committed, Response Lost

```mermaid
sequenceDiagram
    participant C as Client
    participant L as LB
    participant A as Tomcat A
    participant D as Database
    participant B as Tomcat B
    C->>L: POST /orders idempotency-key=K
    L->>A: Forward
    A->>D: Commit order K
    D-->>A: Commit success
    Note over A: A crashes before HTTP response
    L--xC: 502 or timeout
    C->>L: Retry with SAME key K
    L->>B: Forward
    B->>D: Check existing outcome of K
    D-->>B: Existing order id=42
    B-->>C: Return stable result for K
```

Without idempotency, retries create duplicate orders. "Never lose a transaction" and "never duplicate a transaction" are two distinct requirements.

### 14.2. Practical Rules

- Critical operations require an **idempotency key** agreed between client/edge and server, durably persisted per contract.
- Enforce consistency with DB unique constraints/transactions or an outbox.
- Cap retries with exponential backoff + jitter, especially when many clients disconnect together.
- Never unconditionally retry POST/PATCH just to mask 502s.
- When an outcome is unknown, expose a status-query API instead of blindly re-executing business actions.
- For multi-step workflows, design sagas/compensation or proper recovery policies.

### 14.3. Verification Criteria

Do not just count HTTP 200s. Check:

```text
attempts from client: 1 or 2
business order created: exactly 1
payment charged: exactly 1
outbox event published: exactly 1 logical event (deduplicated)
response/state lookup consistent after failover
```

These are **example goals**; at-least-once event pipelines may emit transport retries, yet consumers must remain idempotent so final business side effects never duplicate.

### 14.4. Responses Already Streaming

If A dies while streaming a download, the client receives half a file and hits a connection reset. B cannot resume from that byte offset via session replication. Implement HTTP `Range` requests/resume support, consistent ETag/object versions, or clean client restarts per contract.

## 15. WebSocket, SSE, and Long-Lived Connections

### 15.1. Live Connections Do Not Migrate

HTTP session replication can carry serializable attributes; **WebSocket TCP connections and Jakarta WebSocket Sessions cannot live-migrate from A to B**.

When A crashes, browsers see close/error events and must reconnect through the LB to B. If subscriptions lived only in local memory, they are lost.

### 15.2. What Must Be Tested

1. Connect a test WebSocket client to A through the LB.
2. Subscribe to a channel emitting sequential event IDs.
3. Record `lastReceivedEventId`.
4. Crash A.
5. Client reconnects with **backoff + jitter**, rather than hammering 100 retries/sec.
6. Confirm the new connection lands on B.
7. Re-authenticate and resubscribe under current permissions.
8. Replay missed events from a durable log if event continuity is required.
9. Deduplicate previously received messages.
10. Inspect close reasons, errors, memory, and connection counts.

Never claim "zero lost messages" if your broker uses non-durable pub/sub without replay. UI notifications may tolerate dropped events; business commands need dedicated durability.

### 15.3. Long-Running SSE Responses

SSE is also a long-lived open HTTP response. When A dies, the stream breaks; clients can reconnect using `Last-Event-ID` per SSE/app contract to fetch missed events if the backend maintains an event store.

Test heartbeats, proxy read timeouts, buffer flushing, drain deadlines, and event ordering. Never evaluate SSE using short REST request p95 targets.

### 15.4. Reconnect Storms as a Secondary Outage

If 30,000 WebSocket clients drop simultaneously and reconnect instantly, the LB and Tomcat B can collapse. Apply exponential backoff, jitter, server-advertised retry hints where available, and edge admission control. Dashboards must track reconnect attempts/s, handshakes/s, active connections, send queues, and replay lag.

## 16. Kubernetes: Pod Termination, Readiness, and Grace Periods

### 16.1. Normal Pod Deletion Is Not a Crash

Per Kubernetes documentation, when a Pod begins terminating:

- The control plane marks the endpoint terminating / not ready for regular traffic.
- Kubelet runs any `preStop` hook inside the grace period.
- The container runtime sends a stop signal (typically `SIGTERM` per image/runtime).
- Once the grace period expires, the runtime sends `SIGKILL` to lingering processes.

Default `terminationGracePeriodSeconds` is **30 seconds**, though longer workloads may need adjustments. Never assume every `kube-proxy`/LB drops traffic instantaneously; propagation and open connections linger.

### 16.2. Illustrative Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.test/orders-tomcat:release-123
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /orders/_health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          startupProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
```

This is a **study manifest**, not a production-complete resource: it omits resources, `securityContext`, `serviceAccount`, volumes, Service/Ingress, `imagePullSecrets`, `topologySpreadConstraints`, PDBs, and deployment strategy. Endpoints must genuinely exist, and the image must handle termination signals properly.

### 16.3. Avoid Misunderstanding `preStop`

A `preStop` hook **consumes time from the grace period**. If a hook sleeps 45 seconds while grace is 30 seconds, the process gets `SIGKILL`ed before finishing cleanup. Hooks should perform clear actions—flipping readiness/drain and waiting a bounded propagation window—not sleeping arbitrarily.

If PID 1 is a shell that fails to forward signals, Tomcat may miss termination signals completely. Verify the real entrypoint during drills.

### 16.4. Losing One Pod vs. Losing One Node Are Different Tests

A 3-Pod Deployment scheduled onto a single node has zero node-level HA. When testing failure domains, check topology spread/anti-affinity, `PodDisruptionBudget` (PDB) for voluntary disruptions, and surviving node capacity.

**PDBs do not block involuntary outages** such as node crashes; they govern only certain voluntary evictions. Never assume `minAvailable=2` protects against losing an entire zone.

### 16.5. Restarts Must Wait for Real Readiness

A replacement Pod can show `Running` while the app is still:

- Deploying the WAR and initializing Servlet/JNDI resources.
- Connecting to DBs/brokers.
- Warming caches/JIT.
- Joining the session cluster and transferring state.
- Populating observability/resource pools.

Admit the node into the LB only when the readiness contract proves it **can serve traffic without breaching SLOs**. Premature readiness triggers errors during recovery even with full replica counts.

## 17. Capacity After Losing an Instance

### 17.1. Can the Surviving Node Carry the Load?

Suppose before the fault:

```text
Tomcat A: 250 RPS
Tomcat B: 250 RPS
Cluster total: 500 RPS
Both at 45% CPU, adequate DB pool headroom
```

After A dies, B must handle nearly 500 RPS—**double its prior load**—yet average CPU alone never proves B can handle it. It may hit `maxThreads`, Executor queues, JDBC pools, disk I/O, GC limits, or upstream saturation.

### 17.2. N+1 Capacity

To survive losing one instance, total cluster capacity must still cover peak demand with N-1 nodes. Capacity rarely scales strictly linearly: DB pool caps, shared caches, connection churn, login/session rehydration, and GC pauses all interfere.

Run **survivor-only** load tests with representative traffic, watching p95/p99 tail latency and 5xxs. Never mistake readiness 200 for capacity proof.

### 17.3. Uneven Load Shifting

LB sticky sessions may leave one node holding more users than another. When A dies, existing sessions and reconnect bursts pile onto B; hash routing can skew too. Break metrics down by node, route, tenant tier (never raw user IDs), and release.

### 17.4. Autoscaling Is Not Instant Failover

Cluster autoscalers, HPAs, and replica replacements need time to provision VMs/Pods, pull images, boot JVMs, deploy WARs, pass readiness, and warm up. RTO usually relies on **headroom already present on healthy nodes** during that gap.

If scale-up completes in 90 seconds yet B saturates for the first 60 seconds, the user-experience drill fails.

## 18. External Dependencies and Real Recoverability

### 18.1. Databases and Transactions

Tomcat A and B may both be healthy while sharing one DB. When the DB becomes unavailable:

- Readiness may turn red cluster-wide.
- Requests time out, pinning threads and connection pools.
- Retry storms hammer the DB as it recovers.
- Business transactions can commit with unknown outcomes.

An **instance-loss** drill does not prove DB HA. Run dedicated drills for DB failover and consistency.

### 18.2. Session Stores

With external session stores (Redis/JDBC/external providers), `HttpSession` survival depends on store clustering/replication/durability, TTLs, serialization, and networking. If a single-node store dies on the same host as A, Tomcat failover cannot save sessions.

### 18.3. Local Filesystems and Uploads

If an upload writes temporarily to `/tmp/uploads` on A and A dies mid-flow, B lacks that file. For important data:

- Write to object storage or a shared durable store.
- Use transactional workflows and idempotency.
- Separate temporary staging files from committed artifacts.
- Track upload IDs with resume/cleanup policies.

Never sync `$CATALINA_BASE/work` across nodes to "replicate sessions"; Tomcat work/temp directories are not durable session stores.

### 18.4. Background Jobs and Leader Election

If every Tomcat node runs scheduled cleanup or billing jobs, losing A lets B continue; when A restarts, double execution can happen without coordination.

Define explicit ownership:

- Single leader lease with TTL/fencing where required.
- Durable queues/consumer groups with ack/idempotency.
- Transactional unique constraints.
- Clear retry policies and dead-letter handling.

Never rely on a static boolean or local lock for distributed exclusivity.

### 18.5. Certificate, Config, and Key Consistency

If A and B diverge on TLS, cookie signing, session encryption, or app config, node failover triggers:

- Invalid JWT signatures.
- Authentication logouts.
- CSRF validation failures.
- Redirect loops / URL scheme mismatches.
- Session attribute deserialization errors.

Audit config parity, clock skew, and certificate renewals before running drills.

## 19. Observing Failover via Logs, Metrics, and Traces

### 19.1. Telemetry Touchpoints

```text
Client/synthetic:
  status, request_id, latency, expected business result
LB:
  upstream selected, health state changes, 502/504, retries
Tomcat:
  requestCount, errorCount, threadsBusy, connectionCount, GC
Application:
  route latency, auth/session continuity, business outcome
Session cluster:
  members, replication send/receive, lag/errors, active sessions
Orchestrator:
  Pod Ready, restarts, node condition, endpoint changes
Downstream:
  DB transactions, connection pool waits, broker lag, errors
```

Tomcat's `GlobalRequestProcessor.errorCount` is not a public 5xx ratio—in Tomcat 11 it can increment for status 400 and above. Track status distributions at both the edge and app to see real user impact.

### 19.2. Calculating RTO Responsibly from Timelines

Example:

```text
t0 fault-injected                       10:00:00.000
t1 last successful response from A     10:00:00.100
t2 first edge failure                   10:00:00.300
t3 LB marks A down                      10:00:06.200
t4 first success from B                 10:00:06.500
t5 30 consecutive seconds SLI healthy   10:00:36.500
```

If "stable" is defined as **30 consecutive seconds meeting thresholds**, RTO measured to the end of that stabilization window may be 36.5 seconds—not 6.5 seconds to the first 200. Publish definitions up front rather than moving goalposts after the drill.

### 19.3. Do Not Expose Unprotected Node ID Endpoints

A lab response header like:

```http
X-Drill-Node: tomcat-b
X-Drill-Release: r123
```

belongs only in staging or protected environments; do not leak production topology needlessly. For stronger proof, correlate LB upstream logs and app traces by request ID. Edge caching can return a stale header from an earlier node without touching a backend.

### 19.4. Request Correlation

A request may fail at the LB before hitting Tomcat, so not every edge request ID reaches app logs. When proxies forward correlation headers, enforce trust boundaries so clients cannot forge sensitive trace/span IDs.

Prefer:

- Unique drill ID per window.
- Per-attempt request ID.
- Stable business operation ID / idempotency key.
- Release/node dimensions with bounded cardinality.
- Never place raw JWTs, session cookies, or user PII in metric labels.

### 19.5. Signs Recovery Is Incomplete

- Edge 5xx drops to zero yet p99 remains elevated.
- B serves requests while CPU/threads/DB pool hover near saturation.
- Session markers vanish and users hit login loops.
- Background consumers double-process events.
- WebSockets reconnect without recovering missed events.
- A comes back healthy and immediately starts flapping.
- RPS surges from client retries rather than organic traffic.
- Metrics exporter on A died, skewing cluster dashboards.

A drill succeeds only when **data correctness and steady capacity** hold—not merely when 502s disappear.

## 20. Designing Synthetic Probes That Don't Skew Results

### 20.1. Four Distinct Probe Types

| Probe | Question Answered | Valid Result |
|---|---|---|
| Public HTTP GET | Does the service accept new requests and return valid content? | 2xx + valid body schema |
| Stateful session | Does B still recognize the old cookie? | Unchanged marker and access permissions |
| Business POST | Did the transaction commit exactly once? | One logical operation persisted |
| Long connection | Can clients reconnect/replay? | Subscriptions and event continuity intact |

Add a separate probe tracking **node identity** and **LB pool membership**, without replacing business probes.

### 20.2. Illustrative HTTP Probe Script

For authorized staging/test services, capped around 120 seconds:

```bash
#!/usr/bin/env bash
set -u

URL="https://staging.orders.example.test/orders/_health/ready"
DURATION_SECONDS=120
INTERVAL_SECONDS=1
END_SECONDS=$((SECONDS + DURATION_SECONDS))

while (( SECONDS < END_SECONDS )); do
    timestamp="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    result="$(curl --silent --show-error \
        --connect-timeout 1 \
        --max-time 3 \
        --output /dev/null \
        --write-out 'http=%{http_code} total_s=%{time_total}' \
        "$URL" 2>&1)"
    rc=$?

    printf '%s exit=%s %s\n' "$timestamp" "$rc" "$result"
    sleep "$INTERVAL_SECONDS"
done
```

Note: this script **does not inject faults itself**. An operator triggers the approved fault while the probe runs. It simply polls the configured endpoint lightly. A 1-second loop has coarse resolution and jitter, unable to measure millisecond RTOs. For tight RTO measurement, use tools with monotonic timing, structured logs, and synchronized clocks.

### 20.3. HTTP 200 from Health Checks Is Not Enough

Inspect response bodies or hit a representative business endpoint. If a CDN caches HTTP 200 for 60 seconds, a dead Tomcat goes invisible. For synthetic probes, configure controlled cache bypass or `no-store` routes and verify LB upstream logs.

Never stuff random query strings into metric labels to bust caches; use dedicated `no-store` endpoints with controlled correlation IDs.

### 20.4. Should Session Probes Re-Login?

For stateful apps requiring seamless failover: **never re-login** in the test after A dies, since logging in again hides session loss. Reuse the exact cookie jar and marker created before the fault.

For products that accept re-login: document that explicitly as **expected degradation**, measure impacted users, and never mark it PASS for "zero session loss."

### 20.5. Keep Synthetic Traffic from Polluting Business Metrics

Use dedicated test accounts/tenants, tags, or isolated APIs to separate probes from real users. Yet never hide synthetic probes from drill dashboards—keep a dedicated drill dashboard showing those exact results.

## 21. Sample Timeline for a Drill

### 21.1. Preparation

| Milestone | Action | Evidence |
|---|---|---|
| T-30 min | Confirm approvals, stakeholders, rollback, network scope | Approval / change record |
| T-20 min | Confirm A/B ready, LB pool healthy | LB status + app probes |
| T-15 min | Confirm session replication/membership if applicable | Cluster / JMX logs |
| T-10 min | Run baseline load and all 4 synthetic probes | Dashboard snapshots |
| T-5 min | Verify alert routing and abort thresholds | Monitoring / test channel |
| T-1 min | Record node identities, config versions, freeze unrelated changes | Test metadata |

Sample timeline only, not a rigid schedule. If any prerequisite fails, postpone the fault.

### 21.2. Fault Injection and Observation

```text
T+0s:    Operator declares fault start, records monotonic t0
T+0..5s: Fault takes effect; node A stops or isolated as planned
T+0..30s: LB health/unhealthy transition; synthetic requests continue
T+30..60s: Observe stable traffic on B, session and business results
T+60..90s: Verify retry/WS recovery and remaining capacity
T+90s:   Start approved restore/replacement
T+90..180s: Observe readiness, warm-up, rebalancing, no double execution
```

Milestones are illustrative. Systems with 10-second RTOs or long WebSocket lifetimes adjust timings to match SLOs and measurement tooling.

### 21.3. Node Recovery

When A or A' returns:

1. Confirm no lingering old process still writes state (avoid split-brain).
2. Boot Tomcat and deploy the approved artifact.
3. Verify JDBC/JNDI, credentials, TLS, WAR startup, and session cluster join.
4. Run liveness/readiness and business smoke tests.
5. Admit small canary traffic first, then ramp up if supported by the LB.
6. Monitor latency, GC warm-up, error rates, session state, and connections.
7. Never auto-restore sticky routing to an unready node.
8. Close out once stable capacity/availability holds across the defined window.

**Failback must not trigger a second outage.** A cold-started node suddenly handed half the traffic can spike p99 immediately.

## 22. Reading Results and Scoring PASS/FAIL Cleanly

### 22.1. Scorecard Needs Both Numbers and Correctness

| Check | Illustrative Target | Example Observed | Verdict |
|---|---:|---:|---|
| LB removes A after crash | ≤ 15 s | 8.4 s | PASS |
| First successful response via B | ≤ 20 s | 8.9 s | PASS |
| Stable p95 post-crash | ≤ 30 s, p95 ≤ 400 ms | 24 s | PASS |
| Public 5xx across entire drill | ≤ 1% | 0.6% | PASS |
| Replicated `HttpSession` marker | Zero loss on failover | Marker lost | **FAIL** |
| Business orders exactly once | Zero duplicates | 0 duplicates | PASS |
| WS reconnect + replay | Zero loss of acked events | Gap of 12 events | **FAIL** |
| Restore ready and stable | ≤ 120 s | 95 s | PASS |
| Surviving node DB pool wait | Within policy | 2x threshold | **FAIL** |

Numbers are examples only. **Never average passing rows to score the drill as an overall PASS** if session/data correctness or capacity goals failed.

### 22.2. Calculating Downtime and Error Budget

Suppose "service unavailability" is defined as public SLI requests returning 5xx/timeouts during the drill window:

```text
Eligible requests: 12,000
Bad responses:        72
Bad fraction:         72 / 12,000 = 0.006 = 0.6%
```

This is a **request failure ratio**, not necessarily 0.6% wall-clock downtime; when load varies over time, those two figures diverge.

Calculating time-based downtime requires synthetic timeline samples defining unavailable intervals per contract, with clear resolution and no-data rules. Under sparse traffic, zero requests does not mean the service was healthy.

### 22.3. RTO and RPO per State Type

Report at least:

```text
Service-level RTO: measured from failure to sustained SLI recovery
Availability error ratio: observed across the defined window
HttpSession RPO: latest session marker retained / number of lost updates
Business RPO: missing committed records or duplicate logical operations
WebSocket RPO: missing event IDs / max replay gap
Recovery-to-full-capacity: until replacement/warm-up complete
```

Under asynchronous Tomcat session replication, "RPO=0" must be verified right at the fault boundary rather than inferred from one lucky surviving marker.

### 22.4. Distinguishing PASS, FAIL, and INVALID

- **PASS:** fault hit intended target, telemetry complete, all mandatory criteria met.
- **FAIL:** fault hit intended target, at least one mandatory criterion missed.
- **INVALID:** fault missed target, node carried no load, critical metrics missing, or test fixture broken; draw no HA conclusions.
- **INCONCLUSIVE:** partial evidence only; business/state verification incomplete (e.g., DB audit unverified); repeat cleanly.

Never award PASS when probes stayed green due to caching, clients never hit A, or the LB sent zero load to the killed node.

## 23. Runbook: Abort Thresholds and Rollback Mechanics

### 23.1. Abort Is Part of Test Design

Before injecting faults, set abort triggers on:

- Public 5xx rates and p95/p99 latency.
- Surviving instance thread/connection/JDBC pool saturation.
- DB/broker error rates.
- Impact leaking to out-of-scope users or namespaces.
- Session/data integrity risks.
- Information security / secret or log exposure.
- Scenario exceeding its time budget.

Aborting is not "failing the job"; it protects the system when hypotheses prove wrong.

### 23.2. Recovery Steps When Thresholds Breach

1. **Stop injecting further faults** and confirm operator control.
2. Stop/ramp down synthetic load if it adds to overload.
3. Restore routing strictly to **ready** nodes; never re-add broken nodes just to pad replica count.
4. Boot replacements per runbook, verifying configs and releases.
5. Verify DB/session/broker consistency before opening full traffic.
6. If duplicate side effects occurred, run approved data-reconciliation procedures—never delete records manually in haste.
7. Preserve investigation telemetry/logs while protecting secrets.
8. Notify stakeholders per incident/change procedures.

### 23.3. When Node A Keeps Running Invisible to the LB

During a network partition, A may still have active threads/jobs writing to the database. Before "failing back," check whether **two active writers** or consumers are running the same task. Tasks requiring single ownership need leases/fencing/idempotency.

Never just reconnect the network and flip traffic back on; that invites state divergence or duplicate processing.

### 23.4. Naming the Right Kind of Restart

- **Graceful app redeploy:** Context stop/start inside the JVM.
- **Tomcat process restart:** all Contexts and process threads stop.
- **Pod restart/replacement:** fresh process, new IP/caches/local state.
- **Node reboot:** wipes OS/socket state and all host Pods/services.
- **LB failover:** may not restart Tomcat at all.

Match recovery actions to the actual failure mode, and never lump all of them under "node restart" in postmortems.

## 24. Writing a Postmortem After the Drill

### 24.1. Data to Preserve

```text
Drill ID:
Date / environment:
Change approval:
Application release / Tomcat version / JDK:
LB configuration / health-check parameters:
Session model (local/replicated/external/stateless):
Exact fault mode and injection point:
Target node identity and proof fault took effect:
Baseline traffic and state probes:
Observed timeline t0..t5:
RTO by defined method:
RPO for sessions/business/events:
Public 5xx, p95/p99, capacity impact:
Restoration/rejoin behavior:
Abort/rollback used?:
PASS/FAIL/INVALID per criterion:
Root causes and evidence links:
Action items with owners and due dates:
Repeat test plan:
```

This is a report template outline, not an extra file to create. Only the current Markdown file should be written here.

### 24.2. Don't Blame the Node for State-Design Bugs

If the `HttpSession` marker vanishes, investigate:

- Was replication disabled or `<distributable/>` omitted?
- Was an attribute non-`Serializable` or mutated in place?
- Did `DeltaManager`/`BackupManager` fail to discover peers?
- Did sticky routing stay pinned to A without LB bypass?
- Was async replication still pending?
- Were configs/versions incompatible?
- Did the app self-invalidate the session when keys/cookies shifted?

Never blame "Tomcat clustering is broken" when evidence shows the LB simply misrouted requests.

### 24.3. Prioritizing Action Items

| Priority | Example |
|---|---|
| P0/P1 Data integrity | Duplicate payments, lost committed orders, broken idempotency |
| P1 Availability | LB fails to eject dead node; whole cluster goes down on single-node loss |
| P1 Session security | Invalid auth state or session fixation after takeover |
| P2 Reliability | RTO exceeds target; WS replay gap breaches SLO |
| P2 Capacity | Surviving node hits `maxThreads`/DB pool ceiling |
| P3 Observability | Missing node labels, incomplete synthetic probe telemetry |
| P3 Playbook | Unclear topology-specific rollback/restore steps |

Specific priority tiers belong to your organization; this breakdown illustrates impact-driven triage.

## 25. Mistakes That Produce "False PASS" Drills

| Mistake | Why It Is Wrong | Proper Verification |
|---|---|---|
| Treating two Tomcats as auto-HA | LB/sessions/DB may remain SPOFs | End-to-end tests through public edge |
| Only running `curl localhost:8080` on B | Skips LB routing checks | Send through LB + check upstream logs |
| Killing an idle node receiving no traffic | Causes no real failover | Confirm baseline requests hit A |
| Calling only a health endpoint | Proves zero business correctness | Synthetic API/state/data tests |
| Assuming HTTP 200 means zero session loss | Sessions may reset silently | Check markers and auth roles |
| Seeing `JSESSIONID` survive and claiming replication worked | B may have issued a brand-new session | Verify stored user session data |
| Enabling `SimpleTcpCluster` and claiming `RPO=0` | Async replication has lag windows | Crash right at replication boundary |
| Checking only cluster membership | LB and Context states can diverge | Monitor LB health + app readiness |
| Reading Tomcat p95 while A is dead | A stopped exporting metrics | Public edge SLIs + target health |
| Treating the first 200 as full recovery | Subsequent requests may still fail | Sustained SLI/latency window |
| Using `kill -9` to test graceful termination | Skips draining and callbacks | Separate hard crash vs. planned stop |
| Calling normal Pod deletion a hard crash | Kubelet applies a grace period | Choose the matching fault mechanism |
| Re-logging in during the probe | Masks session loss | Keep original test cookie and marker |
| Retrying POST without idempotency | Duplicates transactions | Durable key/outcome lookups |
| Testing only HTTP GETs | Ignores in-flight/WS/business state | Multi-probe test matrix |
| Assuming PDB blocks node crashes | PDB covers voluntary disruptions mostly | Test involuntary domain failures |
| Treating autoscaling as instant recovery | Pod boot/warm-up takes time | Size surviving-node capacity for SLO |
| Failing back right after process start | WAR/DB/replication unready | Readiness + smoke + traffic ramp |
| Using default multicast on every cloud | Overlays often drop multicast | Verify membership/transport |
| Exposing Tribes ports publicly | Severe session data/security risk | Trusted private networks only |
| Expiring all sessions on node stop | Forces failover users to re-login | Review `expireSessionsOnShutdown` |
| Breaking multiple nodes simultaneously right away | Hides root causes, widens blast radius | One fault per scenario |
| Omitting abort conditions | Can wreck staging/shared services | Define thresholds, owners, rollbacks |
| Taking heap dumps near OOM | Causes pauses/disk fill and PII exposure | Approved diagnostics only |
| Reporting timelines from skewed clocks | Distorts RTO | Sync clocks / use monotonic probes |
| Skipping post-recovery monitoring | Rejoins can trigger secondary outages | Watch warm-up and capacity |
| Ignoring duplicate consumers | Jobs execute twice | Leader leases / idempotency |
| Filtering all test traffic from metrics | Hides drill impact | Use dedicated drill dashboards/probes |

## 26. Checklist Before, During, and After Fault Injection

### Before the Drill

- [ ] Explicit approval for target environment, node, time window, and fault type.
- [ ] Two or more nodes across appropriate failure domains.
- [ ] Surviving nodes hold enough headroom for projected load.
- [ ] State inventory complete: `HttpSession`, auth, DB, files, caches, WebSocket, brokers.
- [ ] Session model understood: stateless, local, replicated, or external store.
- [ ] If using replication: `<distributable/>`, `Serializable`, and membership verified.
- [ ] Session replication network isolated inside trusted boundaries.
- [ ] Active/passive health checks configured; readiness tied to the real Context.
- [ ] Telemetry visible across LB upstreams, Tomcat JMX, app, DB, and clients.
- [ ] Safe test accounts, synthetic data, cookie jars, and idempotency keys ready.
- [ ] Baseline traffic, p95/p99, 5xx, and state markers recorded.
- [ ] RTO/RPO/SLO, sampling windows, PASS/FAIL, and INVALID criteria defined.
- [ ] Abort thresholds, rollback plan, and incident owner assigned.

### During the Drill

- [ ] `t0` recorded with synchronized clock and fault ID.
- [ ] Confirmed target node was actively serving traffic before fault.
- [ ] Fault restricted strictly to the approved instance/failure domain.
- [ ] No unrelated config changes made concurrently.
- [ ] Synthetic probes run continuously, distinguishing network/HTTP/body errors.
- [ ] LB marks target unhealthy and routes new requests to surviving nodes.
- [ ] p95/p99 and 5xx monitored at the **public edge**, not just Tomcat.
- [ ] Session marker verified with the **exact same cookie** post-failover.
- [ ] Committed business outcomes and duplicate prevention verified.
- [ ] WebSocket/SSE reconnect/replay verified if applicable.
- [ ] Threads, JVM GC, DB pools, memory, and queue pressure watched on B.
- [ ] Abort triggered immediately if thresholds are crossed.

### After the Drill

- [ ] Node/replacement restored in safe order.
- [ ] WAR, DB/JNDI, cluster membership, and readiness validated before pool admission.
- [ ] Traffic ramped back up without degrading p99/5xx.
- [ ] Zero duplicate background jobs, stale session owners, or zombie processes.
- [ ] DBs, outboxes, queue offsets, and files reconciled.
- [ ] RTO and RPO computed strictly from pre-agreed definitions.
- [ ] Evidence archived; PASS/FAIL/INVALID scored per criterion.
- [ ] Action items logged with owners, priorities, and verification due dates.
- [ ] Cookie jars/test credentials deleted, temporary permissions revoked, test data cleaned.
- [ ] System monitored post-drill long enough to catch flapping or rejoin regressions.

## 27. Key Takeaways

- **Instance loss** is not just a JVM exit: faults strike networks, Connectors, Contexts, GC pauses, Pods/nodes, or shared dependencies.
- **Failover** shifts requests to healthy nodes; **recovery** ensures user experience, state, and capacity stabilize afterward.
- Multiple Tomcats never guarantee HA if the LB, session store, DB, or failure domain remains an SPOF.
- Define **RTO** from fault start to sustained SLI recovery—not the first HTTP 200; define **RPO** separately across sessions, business data, and event streams.
- Tomcat `SimpleTcpCluster` supports session replication; all-to-all `DeltaManager` and single-backup `BackupManager` carry distinct trade-offs.
- `<distributable/>`, `Serializable` session attributes, accurate membership, and sticky routing are critical prerequisites for Tomcat replication.
- Replication typically occurs after requests complete; in-place mutations risk missing detection, and async replication opens a state-loss window.
- Sticky cookies/`jvmRoute` are **not** session storage and never replace backups.
- LB health and Tomcat cluster membership are **two distinct state sources**; monitor both.
- In-flight requests **running on A** never transfer stacks to B when A dies; non-idempotent operations require idempotency protection on retries.
- WebSockets/SSE cannot live-migrate open connections; design reconnect, re-authentication, and replay where needed.
- Graceful drains and hard crashes are separate tests; Kubernetes Pod deletion applies grace periods and readiness/`EndpointSlice` propagation delays.
- Surviving nodes need enough spare headroom for shifted load; autoscaling does not provide instant failover capacity.
- Never declare PASS from green health endpoints or pretty RPS numbers; verify session markers, transaction outcomes, p99, edge 5xx, and post-failback stability.
- Fault injection demands authorization, bounded blast radius, abort thresholds, rollbacks, evidence, and clear follow-up actions.

## Official References

Content cross-checked against **Apache Tomcat 11.0.29 (Nov 9, 2026)**, Kubernetes, and NGINX/HAProxy documentation, accessed **Nov 28, 2026**. Timeouts, health thresholds, RTO/RPO numbers, and HA capacities in examples are lab illustrations; verify against your actual running versions and configs.

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Cluster Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — ClusterManager / DeltaManager / BackupManager](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Tomcat Manager How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Valve Component and Access Logs](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — JvmRouteBinderValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/ha/session/JvmRouteBinderValve.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Jakarta Servlet 6.1 — HTTP Session Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [NGINX — HTTP Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — HTTP Proxy Module / proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [HAProxy — Configuration Manual](https://www.haproxy.com/documentation/haproxy-configuration-manual/)
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
