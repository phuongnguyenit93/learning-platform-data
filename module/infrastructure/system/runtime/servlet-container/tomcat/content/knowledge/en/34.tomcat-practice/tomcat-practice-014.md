# Practicing Graceful Shutdown and Traffic Shifting

## 1. Objectives and Context

A Tomcat node usually cannot simply stop immediately upon receiving a restart command. At that instant, the node may be processing payment transactions, file uploads, report-generation requests, Servlet asynchronous tasks, WebSocket connections, Server-Sent Events (SSE) streams, or sticky login sessions pinned by a load balancer. Terminating the process too early can return 502/503 errors to clients, sever in-flight requests, force transaction retries, or drop active user state.

**Graceful shutdown** removes a node from receiving new work, lets in-flight work finish within a bounded window, and then stops Tomcat through its normal lifecycle. **Traffic shifting** progressively moves requests or connections from old nodes to surviving nodes or a new-version pool while controlling capacity and service quality.

This lesson belongs to the **Tomcat Practice** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Examples center on Tomcat 10.1, though draining, readiness, timeouts, and rolling-deployment principles apply across versions once verified against matching documentation.

After this lesson, you will be able to:

- Distinguish graceful shutdown, immediate shutdown, connector pause, application stop, and load balancer drain.
- Verify capacity, readiness, health checks, and wait budgets before removing a node from a pool.
- Shift traffic away from a Tomcat node without overloading sibling nodes.
- Track in-flight requests, connections, threads, sessions, WebSockets, and async tasks.
- Configure and understand the limits of `gracefulStopAwaitMillis` in Tomcat 10.1.
- Operate lifecycle and service managers cleanly on Linux and Windows.
- Design rolling restarts, blue-green cutovers, rollbacks, and stuck-drain remediation.
- Verify an old node genuinely receives zero new requests before stopping the process.

## 2. Understanding Key Concepts Before Acting

These mechanisms relate to each other yet do not replace one another.

| Concept | Primary Effect | Automatically Waits for In-Flight Requests? |
|---|---|---|
| Readiness false | Signals the node should not receive new traffic | No; depends on load balancer/orchestrator |
| Load balancer drain | Stops picking the node for new requests/connections per LB policy | May wait for existing connections, depending on LB and protocol |
| Connector pause | Instructs Tomcat to pause a Connector | Should not be treated as a full drain workflow |
| Stop a Context | Stops one web application inside Tomcat | Does not replace load balancer draining |
| Tomcat Service/Server stop | Stops container lifecycle | May include a configurable wait window |
| SIGKILL / force kill | Terminates the process immediately | No |

### 2.1. Readiness vs. Liveness

Readiness answers: is this node fit to receive new traffic? Liveness answers: is the process/container alive or does it need a restart?

During drain preparation, readiness normally flips to false while liveness stays true. Failing liveness just to pull a node out of rotation causes Kubernetes or process supervisors to restart the process mid-drain.

### 2.2. Drain Does Not Immediately Close All TCP Sockets

An HTTP client can keep a persistent keep-alive connection open across multiple requests. WebSocket and SSE clients can hold connections for hours. An LB may stop routing new connections while allowing open ones to finish. Some LBs implement connection draining or deregistration delays; others simply switch backend status.

Know the exact semantics of your LB, proxy, ingress, or service mesh. Never assume marking a backend "disabled" automatically finishes every request on the node.

### 2.3. Graceful Does Not Mean Waiting Forever

A hung request or silent WebSocket client can hold a node open forever without a deadline. Graceful shutdown requires:

- A pre-defined drain deadline.
- Metrics showing what work remains.
- Mechanisms asking clients or the app to close long-lived connections.
- A policy for unfinished work when the deadline expires.
- A way to roll back or resume serving if stopping safely is not possible.

## 3. Traffic Model Across Multiple Tomcat Nodes

Suppose an application runs on three nodes behind a load balancer:

~~~mermaid
flowchart TD
    C["Clients"]
    LB["Load balancer / reverse proxy"]
    A["Tomcat A"]
    B["Tomcat B"]
    D["Tomcat C"]
    C --> LB
    LB --> A
    LB --> B
    LB --> D
~~~

When upgrading Tomcat A, pull A out of the pool first while B and C keep serving. Once A is upgraded and verified, return A to the pool. Repeat for each remaining node.

~~~mermaid
flowchart LR
    S["A serving traffic"] --> R["Mark A not Ready"]
    R --> G["LB drains A"]
    G --> W["Wait for in-flight requests and connections"]
    W --> X["Stop Tomcat A"]
    X --> U["Upgrade / deploy / start"]
    U --> H["Verify health and readiness"]
    H --> T["Return A to pool"]
~~~

### 3.1. Checking Capacity Before Draining a Node

When three nodes split load evenly, pulling one raises load on the remaining two. Before draining, check:

- CPU, heap, GC pauses, and memory headroom.
- Request rate, concurrent requests, and p95/p99 latency.
- Database connection pools and downstream limits.
- Tomcat thread pools and queues.
- Active WebSocket/SSE sessions and long-lived connections.
- Whether remaining nodes match version/config and are healthy.

Never start a rolling restart when remaining nodes already sit near saturation. Scale out extra capacity first or shift traffic in smaller increments.

### 3.2. Never Drain All Nodes Simultaneously

In a small cluster, draining two out of three nodes at once can overload the lone survivor. Drain one node at a time, confirming the upgraded node returns to Ready with stable pools before proceeding.

### 3.3. Node Drain vs. Version Cutover

Draining a node to restart the same version alters serving state only. Blue-green or canary releases also introduce new code, configuration, or schemas. While traffic shifts across versions, verify data and protocol compatibility between old and new builds running side by side.

## 4. Preparing the Application Before Draining

Tomcat cannot automatically understand every business workflow inside your application. Certain behaviors belong in application design.

### 4.1. Exposing a Clear Readiness Endpoint

For example, the application provides:

~~~text
GET /internal/ready
200  -> node can accept new traffic
503  -> node is draining or a dependency is not ready

GET /internal/live
200  -> process is alive
5xx  -> process is no longer healthy
~~~

Paths are illustrative only. Readiness checks should verify the app is fit to serve without running heavy queries or operations capable of causing overload.

Readiness must reflect drain state managed by the app or service controller—such as an in-memory flag or a protected control endpoint. Never let public Internet clients invoke control endpoints to pull nodes in or out of rotation.

### 4.2. Stopping New Background Work

If the application runs schedulers, message consumers, batch workers, or background executors, draining HTTP alone is incomplete. Before stopping:

1. Stop polling or consuming new messages.
2. Stop launching new batch jobs.
3. Let in-flight jobs finish within the deadline.
4. Commit or ack messages only after work succeeds.
5. On deadline expiry, let uncompleted messages retry per broker semantics.

Never ack a message before results are durably persisted. Killing the process after acking but before committing data loses work.

### 4.3. Idempotency and Retries

Clients cannot always tell whether a request succeeded when a socket drops mid-response. For POSTs creating orders, payments, or side effects, enforce idempotency keys, clean transaction boundaries, and bounded retry policies. Never encourage blind client retries on every POST 502.

### 4.4. Keeping Critical State Off Node Heap

Sessions or critical workflow state should not reside solely in single-node memory when traffic must shift freely. Use shared databases, distributed caches, or session replication per architecture. Always test session migration in practice; never assume every `HttpSession` object is serializable or compatible across WAR versions.

## 5. Checking Session Affinity and Sticky Sessions

Sticky sessions keep a client pinned to the node that created its session. That helps when state lives in node memory, yet it prolongs draining.

### 5.1. What Happens When a Node Is Disabled?

Some load balancers stop assigning new sessions to a draining node while continuing to route clients carrying existing cookies/`JSESSIONID` routes to that node. That prevents immediate session loss at the cost of slower drain times.

### 5.2. Choosing a Session Strategy

| Strategy | Pros | Risks / What to Verify |
|---|---|---|
| Sticky sessions, no replication | Simple, fewer network calls | Clients wait for session expiry or reconnect; sudden node loss drops state |
| Session replication | Supports session failover | Serialization, replication lag, version compatibility |
| External session store | Decouples state from nodes | Store latency, availability, schema compatibility |
| Stateless application | Easy traffic shifting | Tokens/claims still require expiry, revocation, and protection |

### 5.3. Never Wipe All Sessions Just to Drain Faster

Invalidating all sessions logs users out, drops carts, and destroys in-progress work. Expire or invalidate sessions solely per planned and communicated policy; never treat mass Manager session expiration as a routine drain step.

### 5.4. JSESSIONID and Route Suffixes

In clustered setups, session IDs can include a node route suffix. LBs read that route to pick backends. When shifting nodes, understand how routes update and how clients receive updated cookies. Never strip or rewrite `JSESSIONID` routes in a proxy without understanding session manager and cluster behavior.

### 5.5. LoadBalancerDrainingValve Has a Narrow Scope

Tomcat provides `LoadBalancerDrainingValve` for a specific scenario with AJP-based load balancers such as `mod_jk` or `mod_proxy_ajp`: when a node enters disabled/draining state yet the LB still forwards requests carrying stale session IDs. The Valve strips the session cookie/URL parameter and issues a redirect so the LB selects another node.

This Valve is not a universal drain mechanism for arbitrary HTTP reverse proxies or LBs. Configure it only when your architecture uses a supported protocol/integration. When used, place it before authentication Valves per official docs so the redirect fires before authentication creates a new session.

## 6. Handling In-Flight HTTP Requests

### 6.1. Synchronous Requests

Synchronous requests finish when the Servlet returns its response. During drain:

- Send zero new requests to the node.
- Let active requests complete within the deadline.
- Watch for abnormally slow requests.
- Identify requests holding open database transactions.
- Keep database pools and executors alive while active requests still depend on them.

### 6.2. Long Uploads and Downloads

Large file transfers run longer than typical API calls. Decide:

- Are in-flight uploads allowed to finish?
- Can clients resume interrupted uploads/downloads?
- Are LB timeouts long enough?
- Are temporary files written to local disk or shared storage?
- If the node stops mid-upload, are temp files cleaned up?

Never slash Connector timeouts right before draining; doing so aborts legitimate active transfers.

### 6.3. Servlet Asynchronous Processing

Requests calling `startAsync()` continue even after the initial Servlet thread returns to the pool. Watching only active request threads can falsely show the node as idle while `AsyncContext` instances remain active.

Track active async operations or expose metrics for them. When draining:

1. Stop accepting new async work.
2. Wait for callbacks/`AsyncContext` to finish.
3. On deadline, call `complete` or return an error per app semantics.
4. Guard callbacks against writing to closed resources.

### 6.4. Application-Managed Scheduled Tasks and Executors

An `ExecutorService` created by your application sits outside Tomcat's Connector thread pool. Manage its shutdown inside `ServletContextListener` or framework lifecycle hooks:

~~~java
import java.util.concurrent.TimeUnit;

executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

This illustrates application executor cleanup. Match wait times and interrupt behavior to your tasks; `shutdownNow()` sends interrupts without guaranteeing instant task exit. Avoid calling it blindly without knowing whether tasks safely roll back or release resources.

## 7. Handling WebSockets and Server-Sent Events

Basic HTTP draining rarely closes long-lived streaming connections cleanly.

### 7.1. WebSockets

WebSocket connections persist across many messages after the initial handshake. Before stopping a node:

1. Remove the node from LB selection for new handshakes.
2. Broadcast a maintenance/reconnect notice if your protocol supports it.
3. Have clients persist state and prepare to reconnect.
4. Close server sessions with an appropriate close code and reason.
5. Clients reconnect to healthy pool nodes and re-authenticate.

Close code `1001` (Going Away) fits server shutdowns cleanly. Ensure unacknowledged messages are either preserved or safely retried by clients.

### 7.2. SSE

SSE streams are long-lived HTTP responses. During drain, send a reconnect/maintenance event and close the response stream. `EventSource` clients normally reconnect automatically; verify retry intervals, `Last-Event-ID`, and event replay support from your data source.

### 7.3. Heartbeats and Idle Timeouts

LBs and proxies can drop idle streams before Tomcat stops. Align timeouts and heartbeat intervals across every hop. When restarting an entire cluster, simultaneous client reconnects can cause thundering-herd spikes; implement exponential backoff and jitter on clients.

### 7.4. Never Let WebSockets/SSE Hang a Node Forever

Long-lived connections may never close voluntarily. Enforce a maximum grace period, send drain signals, and define clear client reconnection behavior. If clients lack reconnect/state recovery, document the disconnect risk in maintenance plans.

## 8. Shifting Traffic at the Load Balancer

The load balancer is the primary control point for stopping new traffic. Tomcat cannot alter pool membership inside external LBs on its own.

### 8.1. General Sequence

1. Verify surviving backends are healthy with sufficient spare capacity.
2. Flip node readiness to false or call the LB's drain/admin API.
3. Set backend state to draining/disabled per LB product semantics.
4. Confirm the LB no longer picks the node for new requests/connections.
5. Honor connection draining policies for existing connections.
6. Monitor active requests, sessions, connections, and error rates.
7. Initiate Tomcat shutdown only after drain conditions are met.

### 8.2. Health Checks Are Not Always Draining

An LB may pull a node upon health check failure while immediately severing open connections. Other LBs expose a dedicated drain state that stops new assignments while preserving active connections.

Check LB documentation for:

- Does drain/disable disrupt existing connections?
- How are sticky sessions handled?
- How long does health check propagation take?
- What is the maximum deregistration delay?
- When the delay ends, does the LB reset sockets or just stop selecting the backend?
- Are graceful reloads or runtime APIs supported?

### 8.3. Never Assume Identical Commands Across Load Balancers

State names vary: `drain`, `disabled`, `maintenance`, `out of rotation`, or `deregister`. Never copy HAProxy, Nginx, or cloud LB commands blindly to another system. Use the API, CLI, or console of your actual LB and confirm the resulting state.

### 8.4. Concrete Example with the HAProxy Runtime API

When using HAProxy with a restricted local admin socket, you can switch a backend server to drain:

~~~sh
echo "set server orders_pool/orders_a state drain" |
  socat stdio /var/run/haproxy/admin.sock
~~~

`orders_pool/orders_a` and the admin socket path are examples; replace them with names and paths from your active configuration.

Inspect status and counters:

~~~sh
echo "show stat" | socat stdio /var/run/haproxy/admin.sock
~~~

Monitor active session and connection counts for the server over time. After upgrading and verifying readiness, return the server to service:

~~~sh
echo "set server orders_pool/orders_a state ready" |
  socat stdio /var/run/haproxy/admin.sock
~~~

In HAProxy, `drain` removes the server from normal load-balancing selection while keeping health checks active and potentially continuing persistent/sticky connections. Monitor sticky behavior and remaining sessions; switching to `maintenance` has different semantics and can interrupt active flows immediately.

Runtime API changes live only in HAProxy's memory, not on disk. Automation or reloads can revert state back to the config file. Sync desired state in your automation and restrict access to the admin socket; never expose admin sockets to untrusted networks.

### 8.5. Weighted Traffic Shifting

When migrating to a new-version pool, ramp traffic gradually, for example:

| Phase | Old Pool | New Pool | Gate Condition |
|---|---:|---:|---|
| Baseline | 100% | 0% | Record SLOs and baseline metrics |
| Canary | 95% | 5% | Errors/latency/CPU within thresholds |
| Expansion | 75% | 25% | Business checks and dependencies stable |
| Split | 50% | 50% | Zero regressions |
| Cutover | 0% | 100% | Observation window passed and rollback ready |

Percentages are illustrative, not rigid rules. Adjust steps and observation windows for sensitive or low-volume workloads.

### 8.6. Avoid Shifting Traffic Across Incompatible Schemas

If a new release alters database schemas, message formats, or session serialization, old and new pools may not run concurrently. Use expand-and-contract migrations:

1. Expand the schema so the old version continues reading/writing safely.
2. Deploy the new application compatible with both old and new schemas.
3. Shift traffic and monitor.
4. Contract by removing old columns/APIs only after all old nodes are retired.

Never complete a full cutover based solely on a health endpoint returning 200.

## 9. Tomcat Connector Pause and Resume

Tomcat Connectors expose `pause()` and `resume()` lifecycle methods, callable via JMX or authorized administrative code. These are Tomcat-level controls and do not replace load balancer draining.

### 9.1. When to Consider Pausing

- Preventing a Connector from accepting new traffic during a controlled maintenance procedure.
- Pausing one specific Connector without shutting down the entire Server.
- Coordinating with LB draining while tracking request and connection metrics.

### 9.2. Pause Does Not Guarantee All Requests Have Completed

The API defines Connector `pause()`/`resume()`, yet you must not assume every request type, keep-alive socket, async request, WebSocket, or SSE stream is drained simply because `pause()` succeeded. Actual behavior depends on protocol handler and connection state; test on your exact Tomcat version and Connector.

### 9.3. Invoking via JMX

Tomcat registers lifecycle components as MBeans. Use a JMX client or a secured `JMXProxyServlet` to inspect MBeans and invoke operations.

JMXProxy pattern:

~~~text
GET /manager/jmxproxy/?invoke=BEANNAME&op=pause&ps=
GET /manager/jmxproxy/?invoke=BEANNAME&op=resume&ps=
~~~

Fetch the exact `BEANNAME` via JMX query on the target instance rather than guessing ObjectNames. Manager JMX Proxy requires administrative roles. Restrict access to management networks or loopback with authentication and TLS; never expose Manager endpoints to the Internet.

### 9.4. Control Sequence

1. Pull the node from the LB pool.
2. Verify the LB stopped selecting the node.
3. Inspect active requests and long-lived connections.
4. If required by procedure, invoke `Connector.pause()` via management channel.
5. Watch metrics and logs.
6. Once stop conditions hold, stop Tomcat.
7. If aborting maintenance, invoke `resume()` and verify traffic recovery before re-enabling the node in the LB.

### 9.5. Avoid Unplanned Connector Pauses While LB Considers Node Healthy

If the LB still marks the node healthy and forwards requests, pausing the Connector causes client errors or forces the LB to fail health checks unexpectedly. In rolling maintenance, LB draining normally comes first.

## 10. Configuring gracefulStopAwaitMillis in Tomcat 10.1

Tomcat 10.1 adds `gracefulStopAwaitMillis` on `StandardService`. When stopping the Service, Tomcat instructs protocol handlers to close server sockets gracefully and waits for active connections to close before stopping the container hierarchy.

### 10.1. Critical Requirement: bindOnInit

This attribute applies only to Connectors configured with `bindOnInit="false"`. The default for `bindOnInit` is `true`. With `bindOnInit=true`, sockets bind at Connector `init` and unbind at `destroy`; with `false`, sockets bind at `start` and unbind at `stop`.

Consequently, setting `gracefulStopAwaitMillis` on `<Service>` while leaving `bindOnInit` at its default `true` will not wait as expected.

### 10.2. Example Configuration

Illustrative fragment only; preserve all Engine/Host/Realm/Valve and Connector settings needed by your environment:

~~~xml
<Service name="Catalina" gracefulStopAwaitMillis="30000">
    <Connector
        port="8080"
        protocol="HTTP/1.1"
        bindOnInit="false"
        connectionTimeout="20000"
        keepAliveTimeout="10000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Host and application configuration -->
    </Engine>
</Service>
~~~

Here the Service waits up to 30 seconds for connections to close. Choose timeouts matching your request durations, LB drain delays, and orchestrator/service manager stop windows.

If omitted, `gracefulStopAwaitMillis` defaults to `0`; values of `0` or less mean no wait. Increase it only after testing drain behavior on your actual protocol handler and workload.

### 10.3. What Happens When the Timeout Expires?

If connections remain open when `gracefulStopAwaitMillis` expires, shutdown proceeds anyway. It is a deadline, not a guarantee every request succeeded. Log lingering connections and investigate what work remained open.

### 10.4. Never Configure an Infinite Wait

A stalled socket, unclosed WebSocket, or client omitting FIN would hang shutdown indefinitely. Always enforce a finite deadline alongside dedicated handling for long-lived sessions.

### 10.5. Do Not Confuse with connectionTimeout

`connectionTimeout` governs how long the Connector waits for the request line after accepting a socket. `keepAliveTimeout` governs waiting for the next request on an idle keep-alive socket. `gracefulStopAwaitMillis` governs how long the Service waits for connections to close during shutdown. Each solves a distinct problem.

### 10.6. This Setting Does Not Replace LB Draining

`gracefulStopAwaitMillis` does not update LB backend state, migrate sticky sessions, signal WebSocket clients, or flip readiness probes. Always drain at the LB first, then rely on Tomcat's wait window as defense in depth.

## 11. Stopping Tomcat via Lifecycle/Service Managers

### 11.1. Linux with catalina.sh

When running via shell scripts with the shutdown port enabled, the standard stop command is:

~~~sh
CATALINA_HOME=/opt/tomcat
CATALINA_BASE=/srv/tomcat/orders
export CATALINA_HOME CATALINA_BASE
"$CATALINA_HOME/bin/catalina.sh" stop
~~~

This sends the shutdown command configured on `<Server>`. Run under the matching user, `CATALINA_BASE`, and instance. Never send a shutdown command to the wrong Tomcat instance on the same host.

### 11.2. Linux with systemd

~~~sh
systemctl status tomcat-orders.service
systemctl show tomcat-orders.service -p ExecStart -p ExecStop -p TimeoutStopUSec -p KillSignal
systemctl stop tomcat-orders.service
systemctl status tomcat-orders.service
~~~

The unit name is illustrative. Inspect your real unit file to see whether `ExecStop` invokes `catalina.sh stop`, Commons Daemon, or sends a signal. `TimeoutStopSec`/`TimeoutStopUSec` must exceed your drain deadline plus cleanup time; if too short, systemd escalates to killing the process.

### 11.3. Windows Service

Tomcat Windows Services are commonly managed via Apache Commons Daemon/Procrun. Verify the exact service name and `StopTimeout`. Example commands:

~~~powershell
Get-Service -Name TomcatOrders
Stop-Service -Name TomcatOrders
Get-Service -Name TomcatOrders
~~~

`TomcatOrders` is an example name. Stop only the verified service belonging to the draining node. Check Procrun's `StopTimeout` and logs to verify graceful exit vs. timeout.

### 11.4. Shutdown Port

`Server.port` in `server.xml` receives the shutdown command. Setting `port="-1"` disables the shutdown port. That suits certain service managers, though standard `catalina.sh`/`catalina.bat stop` cannot stop the instance via the port afterward.

Before modifying the shutdown port, confirm how your service manager stops and starts Tomcat. Never expose the shutdown port externally; restrict it to loopback or disable it when unused.

### 11.5. Never Use Force Kill as the Default Stop Method

`kill -9`, `taskkill /F`, or `Stop-Process -Force` bypass shutdown hooks and application cleanup. Reserve forced kills for incident policy when a process refuses to exit and operators accept the impact. Always capture thread dumps and logs beforehand to identify what stalled shutdown, and enforce explicit deadlines.

## 12. Designing the Drain Time Budget

The total budget must cover every phase, not just Tomcat's internal wait.

Illustrative time budget:

| Phase | Illustrative Duration |
|---|---:|
| LB propagation and confirmation of zero new routing | 10 seconds |
| Waiting for short HTTP requests to finish | 20 seconds |
| Waiting for long/async business requests | 30 seconds |
| Closing WebSocket/SSE streams per protocol | 15 seconds |
| Tomcat Service graceful wait | 30 seconds |
| Process cleanup and verification | 10 seconds |

Phases may overlap depending on architecture. Treat this table as a budgeting guide rather than universal defaults.

### 12.1. Nested Timeouts

If the LB deregistration delay is 60 seconds while systemd's `TimeoutStopSec` is 30 seconds, the process gets killed before the LB finishes draining. If an orchestrator's `terminationGracePeriodSeconds` is shorter than the app shutdown window, shutdown hooks are cut short.

Enforce proper nesting:

~~~text
Orchestrator termination grace
    >= LB drain window
     + application/Tomcat graceful wait
     + process cleanup margin
~~~

Total budgets must reflect how the orchestrator executes `preStop`, readiness propagation, and signal delivery. Measure real execution rather than mechanically summing overlapping stages.

### 12.2. Grace Periods Cannot Override External Timeouts Arbitrarily

Clients, proxies, LBs, and orchestrators enforce their own timeouts. If a request runs 10 minutes while the LB drops connections at 1 minute, setting `gracefulStopAwaitMillis` to 10 minutes will not stop the LB from closing the connection. Align timeouts and contracts across every hop.

### 12.3. Deadlines and Force Policy

When the deadline expires:

- If safe short requests are nearly finished, weigh SLO impact and remaining cluster capacity before extending briefly.
- If requests hold open transactions, determine commit/rollback state.
- If WebSockets remain open, send close/reconnect signals where supported.
- If the process is hung, capture thread dumps and logs prior to escalation.
- Never wait indefinitely solely because active connections have not hit zero.

## 13. Monitoring Drain Progress

Do not rely on a single health endpoint. Monitor the LB, Tomcat, and application simultaneously.

### 13.1. Load Balancer Metrics

- Backend state: active, draining, disabled, or deregistered.
- New requests routed to the node.
- Active connections and in-flight requests.
- Sticky-session requests still returning to the node.
- Connection closes, timeouts, and resets.
- Upstream 5xx/502/503 and retry rates.

### 13.2. Tomcat Metrics

- Connector `currentThreadCount`/`currentThreadsBusy`.
- `GlobalRequestProcessor` `requestCount`, `errorCount`, `processingTime`, `bytesReceived`/`bytesSent`.
- Connector connection counts and protocol-specific gauges.
- Executor `activeCount`/`queueSize` if using a shared Executor.
- JVM heap/non-heap, GC pauses, CPU, and thread counts.
- Application active requests, async operations, and background jobs.

Exact metric names depend on JMX exporters, monitoring agents, and Tomcat version. Verify MBeans and attributes on the live instance.

### 13.3. Application Metrics

- Active requests by route and duration.
- Open transactions and rollbacks.
- Active uploads/downloads.
- Pending `AsyncContext` instances.
- Active WebSocket/SSE sessions.
- Message queue consumer in-flight/unacked counts.
- Running scheduled/batch jobs.
- Session count and session creation rate.

### 13.4. Access Logs

Access logs reveal the last requests reaching the node from clients/LBs along with response statuses. Include request ID, node identity, and duration per policy. Never log tokens, cookies, sensitive payloads, or raw session IDs unnecessarily.

### 13.5. Confirming the Node Receives No New Requests

After placing the node in drain state on the LB:

1. Confirm backend state on the LB.
2. Watch per-node request rates drop toward 0 or approved probe traffic only.
3. Check access logs for new request IDs.
4. Send a controlled management probe if needed without confusing public health checks for user routing.
5. Monitor remaining sticky sessions and long-lived connections.

## 14. Practice: Rolling Restart of a Node

Assume three nodes—`orders-a`, `orders-b`, `orders-c`—sit behind an LB, and `orders-a` is upgraded first.

### Step 1. Capture Baseline

Record:

- Tomcat/JDK/WAR versions.
- Node IDs, LB pool membership, and health status.
- Traffic rate, p95/p99 latency, and 5xx rates.
- Active sessions and connections.
- Spare capacity on `orders-b` and `orders-c`.
- Configuration versions and rollback artifacts.

### Step 2. Verify Remaining Pool Capacity

Confirm `orders-b` and `orders-c` are healthy with database and message broker headroom. If capacity is tight, scale out or defer the restart.

### Step 3. Drain orders-a

Switch backend state on the LB or flip readiness to false if the LB honors it. Wait for config propagation and confirm zero new requests land on `orders-a`.

### Step 4. Wait for In-Flight Requests and Connections

Track HTTP, async, uploads/downloads, WebSockets, SSE, sticky sessions, and background jobs. Broadcast maintenance/reconnect notices where supported.

### Step 5. Confirm Stop Criteria

Criteria typically include:

- Zero active business requests remaining.
- Active HTTP connections down to acceptable bounds.
- WebSockets/SSE closed or reconnected elsewhere.
- Background jobs and message consumers stopped polling.
- No pending transactions or resource pool holds.
- LB still holds the node in drain state.

### Step 6. Stop Tomcat

Stop via `catalina.sh stop`, systemd, or Windows Service per node setup. Give the process its configured cleanup window. Avoid force kills before deadline expiry and evidence capture.

### Step 7. Upgrade/Deploy

Update binaries, WARs, or configs per release procedure. Verify file permissions, `CATALINA_BASE`, JDK, secrets, ports, JNDI resources, and node-specific settings.

### Step 8. Start and Warm Up

Start Tomcat, wait for startup completion, and inspect logs. Call readiness, verify database/JNDI, caches, auth, JSP/JSTL, and WebSocket endpoints. Keep warm-up load bounded so the cold node is not overwhelmed.

### Step 9. Canary Traffic

Route a small traffic fraction to the updated node if the LB supports weights. Watch 5xx errors, latency, threads/heap, DB connections, and business metrics. Never jump straight to 100% after one `curl` 200.

### Step 10. Return Node to Pool

Once acceptance criteria pass, mark the node healthy/active. Confirm traffic flows to the upgraded node and metrics stay stable.

### Step 11. Proceed to the Next Node

Drain `orders-b` only after `orders-a` stabilizes and pool capacity stays healthy. Repeat one node at a time.

## 15. Practice: Blue-Green Traffic Cutover

Blue-green uses two pools:

~~~text
Blue  = current version pool
Green = new version pool
~~~

Workflow:

1. Deploy Green and run smoke/integration tests prior to user traffic.
2. Confirm database/schema compatibility with Blue during parallel operation.
3. Shift a small slice of traffic to Green.
4. Monitor SLOs and business metrics.
5. Ramp traffic in steps.
6. Once Green carries 100% traffic stably, drain Blue.
7. Keep Blue ready to restore during the rollback window.
8. Only after the rollback window passes, decommission Blue and contract old schema items.

### 15.1. Sessions and WebSockets in Blue-Green

Sessions created on Blue may be unreadable on Green if session stores or serialized classes diverge. WebSockets connected to Blue stay pinned to Blue nodes until closed. Plan for:

- Shared/external session stores with compatible schemas.
- Client reconnection and state restoration.
- Backward/forward-compatible message schemas.
- LB stickiness and routing rules during overlap.

### 15.2. Rolling Back

If Green fails, shift traffic back to Blue via the LB. Keep Blue running without restarting while it remains healthy. Keep Green out of rotation for investigation, preserving logs, metrics, and artifact checksums. If database schemas changed, application rollbacks must remain compatible with the new schema; never blindly run destructive schema rollbacks once new-format data may exist.

## 16. Kubernetes: preStop, Readiness, and Termination Grace

In Kubernetes, Pod termination triggers readiness removal, `preStop` hooks, and termination signals to containers. Exact timing and sequencing depend on kubelet, endpoint propagation, and Pod settings.

Illustrative fragment:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: tomcat
      image: example/orders-tomcat:release
      lifecycle:
        preStop:
          exec:
            command:
              - /opt/app/bin/drain-and-wait.sh
~~~

This is a fragment, not a complete manifest. The script should:

1. Mark application readiness false.
2. Wait a bounded time for EndpointSlice/LB propagation.
3. Wait for active requests and long-lived connections per policy.
4. Exit before `terminationGracePeriodSeconds` elapses.

### 16.1. Avoid Blind Fixed Sleeps Without Checking State

A hardcoded `sleep 30` may be too short when endpoint propagation lags or waste time when draining finishes early. Poll readiness and active request gauges with a deadline and log exit reasons.

### 16.2. Signals and Processes

Container entrypoints must forward signals to the main JVM/Tomcat process (`exec` form or a proper init). If a shell wrapper keeps PID 1 without forwarding signals, Tomcat may never receive `SIGTERM` as expected.

### 16.3. terminationGracePeriodSeconds

Set it higher than drain + shutdown + cleanup time. Once the grace period expires, kubelet sends `SIGKILL`. Remember that `preStop` execution time runs inside `terminationGracePeriodSeconds` rather than adding onto it.

### 16.4. Pod Disruption Budgets

`PodDisruptionBudget` caps voluntary Pod evictions during cluster operations. It does not replace readiness checks, capacity planning, application draining, or long-lived connection handling.

## 17. Docker and Service Managers

### 17.1. Docker Stop Timeout

`docker stop` sends a stop signal and waits for the timeout before force-killing. Verify your entrypoint, whether the JVM receives the signal, shutdown hook execution, and timeout sizing. If Tomcat is not PID 1 or a wrapper swallows signals, graceful shutdown will not trigger.

### 17.2. Compose Rolling Maintenance

Single-host Docker Compose does not provide an LB with full drain semantics on its own. With a reverse proxy in front, update proxy/backend state before running `docker stop`. Never run `docker compose down` across the entire stack when replacing just one Tomcat node.

### 17.3. systemd TimeoutStopSec

Size `TimeoutStopSec` to fit the entire shutdown deadline. If the unit calls `catalina.sh stop`, ensure script and manager coordinate cleanly; if systemd sends `SIGTERM`, verify the Tomcat JVM handles it as expected.

### 17.4. Windows Procrun StopTimeout

Procrun uses `StopTimeout` to wait for graceful service exit. Set the timeout sufficiently high and verify `StopMethod`/`StopMode` match how the service was installed. Check both Commons Daemon logs and Tomcat logs to distinguish wrapper errors from application errors.

## 18. Failure Scenarios and Remediation

| Scenario | Symptoms | Action |
|---|---|---|
| LB continues sending new requests | Request rate fails to drop | Check backend state, health propagation, sticky sessions |
| Drain stalls | Active connections do not fall | Classify HTTP keep-alive, WebSocket, SSE, upload, async |
| Requests return 502 during drain | LB closes sockets early or backend stops early | Compare drain delay, timeouts, and stop ordering |
| Sessions lost after node switch | Users logged out or state missing | Check stickiness, replication/store, session serialization |
| WebSocket reconnect storm | Many clients reconnect simultaneously | Add backoff/jitter, stagger node rotation, send close signals |
| Surviving nodes overload | CPU/p99/5xx spike after pulling node | Halt rollout, rebalance traffic or add capacity |
| Tomcat hangs on stop | Lingering threads/jobs/sockets | Capture thread dumps, check JMX, app executors, and deadlines |
| systemd force-kills process | Service timeout shorter than Tomcat cleanup | Increase/tune `TimeoutStopSec`, verify `ExecStop` |
| Upgraded node stays Not Ready | Health dependency failing | Keep out of pool, check startup logs/config/JNDI |
| Rollback fails | Incompatible new schema/protocol | Use backward-compatible migrations and artifact rollback |
| Shutdown port unresponsive | `catalina.sh stop` fails to stop | Check `Server.port=-1` and service manager |
| Another Connector still serves traffic | HTTP drained while AJP/HTTPS stays open | Inventory every Connector and LB path |

### 18.1. Unusually Slow In-Flight Requests

Check access logs, sanitized request URIs, thread dumps, database queries, external HTTP calls, and lock contention. Decide whether requests can finish naturally, should be canceled, or need extra wait time. Never interrupt all threads indiscriminately while some hold active transactions or resources.

### 18.2. Connection Count Never Reaches Zero

Categorize open connections:

- Idle keep-alive sockets.
- HTTP/2 multiplexed connections.
- WebSockets.
- SSE streams.
- Client uploads/downloads.
- Connections reading request bodies.
- Health-check and monitoring probes.

Set `keepAliveTimeout` appropriately for workload and policy. Avoid lowering timeouts abruptly mid-maintenance without assessing client impact.

### 18.3. Requests Still Trickle Into a Drained Node

The LB may experience propagation lag, honor sticky sessions, or reuse pre-opened backend connections. Inspect request timestamps and source IPs. When LBs pool backend connections, examine their backend connection pool draining rules.

### 18.4. Node Stopped While Clients Still Receive Responses

Clients or proxies may retry onto healthy nodes, serve cached responses, or reuse connections. Correlate request IDs, backend node IDs, and versions to see which node actually replied. Never treat a single HTTP 200 as proof the stopped node is still serving.

## 19. Rollback and Stop-Rollout Criteria

### 19.1. Criteria to Halt Rollout

- Error rate exceeds threshold.
- Sustained p95/p99 latency spike.
- Database pool exhaustion or downstream throttling.
- Readiness failures on upgraded nodes.
- Excessive WebSocket/SSE disconnects.
- Rising session errors or authentication failures.
- Remaining nodes running out of capacity.

### 19.2. Rolling Back Before Stopping Old Nodes

When old nodes remain running and healthy, shift traffic back via the LB without restarting them. Keep old nodes alive until new versions pass verification. If old nodes were already stopped, start them with the previous artifact/config and verify readiness before rejoining.

### 19.3. Never Roll Back Schemas Blindly

If the new version wrote data to new schema structures, rolled-back code may fail to read it. Rely on expand/contract migrations alongside tested backup/restore plans. Maintain compatibility layers across overlapping releases.

### 19.4. Post-Rollback Actions

Keep the faulty node out of the LB, gather logs/thread dumps/metrics, compare config and artifact checksums, and open an incident record. Never automatically re-enable a node simply because its process restarted.

## 20. Staging Lab: Verified Graceful Shutdown

Practice in a test environment with at least two Tomcat nodes or a simulated LB. Never deliberately stop production nodes merely to rehearse procedures.

### Lab 1. Baseline Measurement

1. Run two Tomcat nodes with the identical WAR.
2. Register both in the LB pool.
3. Generate steady HTTP traffic and establish several sessions.
4. Record request rate, latency, 5xx errors, active connections, and session counts.

**Criterion:** identify each node ID in logs and observe balanced traffic distribution.

### Lab 2. Draining One Node

1. Pick node A.
2. Set readiness false or move A into drain state on the LB.
3. Confirm new requests route exclusively to node B.
4. Keep a long-running test HTTP request active on A.
5. Watch A finish that request and drop its connection count.

**Criterion:** node A receives zero new work while in-flight requests finish per policy.

### Lab 3. Testing Keep-Alive

1. Use a client maintaining HTTP keep-alive.
2. Put the node into drain state.
3. Send another request over the existing client connection.
4. Observe how the LB and Tomcat handle the already-open connection.

**Criterion:** understand how LB draining affects open connections and follow-up requests.

### Lab 4. Testing WebSockets/SSE

1. Open a WebSocket or SSE connection to node A.
2. Drain A from the LB.
3. Emit a maintenance signal or close the connection per policy.
4. Confirm the client reconnects to node B.
5. Verify state/messages are neither duplicated nor lost unexpectedly.

**Criterion:** long-lived connections never pin the node indefinitely, and clients recover per contract.

### Lab 5. Testing gracefulStopAwaitMillis

1. Use a staging Tomcat version supporting the attribute.
2. Set `bindOnInit=false` on the Connector and configure `gracefulStopAwaitMillis`.
3. Hold an active test connection open.
4. Trigger stop via your lifecycle manager.
5. Observe wait duration, logs, and remaining connections at timeout.

**Criterion:** distinguish Service wait time from LB draining and application-level graceful handling.

### Lab 6. Testing Timeout Expiry

1. Start a test request lasting longer than the graceful wait budget.
2. Begin draining.
3. Let the deadline expire.
4. Record remaining requests/connections and the stop outcome.
5. Verify application rollback, cancellation, or retry handling.

**Criterion:** recognize that graceful wait enforces a finite deadline and the process still stops even if work remains unfinished.

### Lab 7. Rolling Restart

1. Drain node A.
2. Stop, upgrade, and start A.
3. Verify readiness, JSP/API/DB/WebSockets.
4. Send canary traffic to A.
5. Return A to the pool.
6. Only once A stabilizes, repeat for node B.

**Criterion:** neither node is unavailable simultaneously and capacity stays within bounds.

## 21. Pre-, During-, and Post-Shutdown Operations Checklist

### Before Draining

- [ ] Approved change window, operator, and rollback owner assigned.
- [ ] Confirmed target node, service, `CATALINA_BASE`, and Tomcat version.
- [ ] Surviving nodes are healthy with adequate spare capacity.
- [ ] LB drain behavior verified.
- [ ] Readiness and liveness endpoints separated.
- [ ] Metrics available for active requests/connections/sessions.
- [ ] Policies defined for WebSockets/SSE/async/uploads/background jobs.
- [ ] Session state and retry/idempotency behavior evaluated.
- [ ] LB, Tomcat, and service manager/orchestrator timeouts properly nested.
- [ ] Previous artifacts and configs staged for rollback.

### During Draining

- [ ] Node excluded from new traffic selection.
- [ ] New request rate to the node drops as expected.
- [ ] Sticky sessions and connection reuse monitored.
- [ ] Active requests and async jobs decreasing.
- [ ] WebSockets/SSE notified and closing/reconnecting per policy.
- [ ] Background consumers stopped polling new work.
- [ ] No abnormal 5xx or latency spikes on surviving nodes.
- [ ] Process not stopped before stop criteria pass or deadline expires.

### After Stopping

- [ ] Tomcat process exited cleanly per lifecycle manager.
- [ ] Connector ports closed.
- [ ] LB keeps the node out of rotation.
- [ ] Logs show no unhandled critical shutdown exceptions.
- [ ] Upgrade/deployment applied to the exact `CATALINA_BASE`.
- [ ] Node started and readiness passes.
- [ ] Smoke tests and business checks pass.
- [ ] Canary traffic preserves SLOs.
- [ ] Node returned to pool under observation.
- [ ] Proceed to the next node only once the pool stabilizes.

## 22. Self-Review Questions

**Q1.** Why can you not simply run `catalina.sh stop` while a node remains in the LB pool?

**Hint:** The LB may still route new requests during shutdown; clients receive errors and active requests get severed. Drain traffic first.

**Q2.** Does setting readiness to false automatically wait for active requests to finish?

**Hint:** No. It only signals the node should not receive new traffic; draining depends on the LB/orchestrator.

**Q3.** What precondition applies to `gracefulStopAwaitMillis` in Tomcat 10.1?

**Hint:** It applies only to Connectors with `bindOnInit=false`; the default is `bindOnInit=true`. Once expired, Service shutdown continues.

**Q4.** Does `Connector.pause()` replace LB draining?

**Hint:** No. Pause/resume acts on the Connector; the LB must still be updated to stop routing new traffic and handle connections per policy.

**Q5.** Why do WebSockets require separate handling?

**Hint:** They are long-lived connections that may never terminate on their own. Apps need close signaling, reconnection, and state recovery.

**Q6.** Why do sticky sessions lengthen drain times?

**Hint:** The LB may keep routing clients holding `JSESSIONID` back to the old node even after stopping new session assignments there.

**Q7.** Is stopping a Context in Tomcat Manager equivalent to node draining?

**Hint:** No. Stopping a Context makes the app unavailable and requests return 404. The LB must still manage node routing and traffic.

**Q8.** Why should you avoid force-killing immediately whenever active connections have not reached zero?

**Hint:** Active requests, transactions, or jobs may still need cleanup. Classify connections, enforce deadlines, and follow escalation policy.

**Q9.** How should `TimeoutStopSec` or `terminationGracePeriodSeconds` relate to draining?

**Hint:** It must cover LB propagation/drain, Tomcat wait, and cleanup with safety margin so supervisors do not kill the process prematurely.

**Q10.** Why avoid shifting 100% traffic to an upgraded node right after a health endpoint returns 200?

**Hint:** Validate dependencies, business flows, JSP/APIs, sessions, WebSockets, metrics, and capacity via canary traffic first.

## 23. Conclusion

Graceful shutdown and traffic shifting coordinate the load balancer, Tomcat lifecycle, application code, session store, and service manager. Begin by halting new traffic routing, monitor and complete in-flight work, handle long-lived connections explicitly, and stop Tomcat last.

In Tomcat 10.1, Connectors expose `pause`/`resume`, and `StandardService` provides `gracefulStopAwaitMillis`—which waits for connections to close only when Connectors set `bindOnInit=false`. That setting supports container shutdown without replacing LB draining or application-level handling. Session affinity, WebSockets/SSE, async requests, and background jobs each require dedicated plans.

Safe rolling restarts depend on spare capacity headroom, accurate readiness checks, properly nested timeouts, per-node telemetry, canary verification, and tested rollbacks. Move to the next node only after the newly upgraded node proves stable.

## 24. Official References

- Apache Tomcat 10.1 — The Service Component (`gracefulStopAwaitMillis`): https://tomcat.apache.org/tomcat-10.1-doc/config/service.html
- Apache Tomcat 10.1 — The HTTP Connector (`bindOnInit`, `keepAliveTimeout`, executor termination): https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Connector JavaDoc (`pause`/`resume`): https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/connector/Connector.html
- Apache Tomcat 10.1 — Lifecycle JavaDoc: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Lifecycle.html
- Apache Tomcat 10.1 — Server Component (shutdown port): https://tomcat.apache.org/tomcat-10.1-doc/config/server.html
- Apache Tomcat 10.1 — Manager App How-To (stop Context, JMX Proxy): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 — Load Balancer Draining Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Load Balancer Draining Valve JavaDoc: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/valves/LoadBalancerDrainingValve.html
- Apache Tomcat 10.1 — Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — Windows Service How-To: https://tomcat.apache.org/tomcat-10.1-doc/windows-service-howto.html
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
- Kubernetes — Pod Disruptions and PodDisruptionBudget: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- HAProxy Runtime API — set server state and drain: https://www.haproxy.com/documentation/haproxy-runtime-api/reference/set-server/
