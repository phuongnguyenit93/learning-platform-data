# Configuring Timeout, TCP Keepalive, and Connection Limits in Redis

Redis serves many clients over long-lived TCP connections. A connection may be processing a command, sitting idle in a connection pool, waiting for Pub/Sub messages, or interrupted by the network. Connection management therefore needs to answer three distinct questions: should Redis close a client that has not sent commands for a long time, can the network detect when the other peer has disappeared, and does the server have enough resources to accept additional connections?

This lesson focuses on the **timeout**, **tcp-keepalive**, and **maxclients** parameters on the Redis side, along with how to verify and operate them. The practical context is a Java application using Redis for caching or key–value storage, though the same principles apply to applications using Strings, Hashes, Sets, Sorted Sets, and Streams.

## 1. Distinguishing the Three Parameters

| Redis Parameter | Unit | Primary Effect | Common Default in Self-Hosted Redis |
| --- | --- | --- | --- |
| **timeout** | Seconds | Closes normal client connections after prolonged inactivity at the Redis protocol layer | **0** (do not disconnect solely for being idle) |
| **tcp-keepalive** | Seconds | Instructs the OS to use TCP keepalive to probe idle connections and help maintain state across network devices | **300** |
| **maxclients** | Number of connections | Caps the number of concurrent clients Redis accepts | **10000** |

The values in the last column are common Redis Open Source defaults, not guarantees for every version, distribution, or managed Redis service. Always inspect the actual server with **CONFIG GET**.

The three parameters operate at three different layers:

- **timeout**: Redis measures elapsed time since meaningful client interaction. Set to 0 to disable idle connection closing under this policy.
- **tcp-keepalive**: The OS exchanges probe packets at the TCP layer. This is not a Redis **PING** command, does not refresh key TTLs, and does not replace application command timeouts.
- **maxclients**: Redis decides whether to accept new clients. It does not determine whether a Redis command executes fast or slowly.

For example, **timeout 600**, **tcp-keepalive 120**, **maxclients 2000** means: Redis may close a normal connection after more than about 600 seconds of inactivity; the OS may probe sockets with TCP keepalive per the corresponding policy; and Redis caps concurrent client connections at roughly 2,000, provided OS resource limits allow.

~~~mermaid
flowchart TD
    A["Java application / connection pool"] --> B["TCP over network, NAT, or proxy"]
    B --> C["Redis accepts connection"]
    C --> D{"Reached maxclients?"}
    D -->|Yes| E["Reject new client"]
    D -->|No| F["Client served"]
    F --> G["Redis tracks idle time: timeout"]
    F --> H["OS tracks TCP: tcp-keepalive"]
    G --> I["May close idle client"]
    H --> J["Probes peer and helps keep network state alive"]
~~~

**Note:** the **timeout** and **tcp-keepalive** branches work independently. TCP keepalive packets do not count as Redis commands to reset Redis's idle timer.

## 2. Configuring `timeout`: Handling Idle Connections

### 2.1. Meaning and How to Choose

In the Redis configuration file:

~~~conf
# 0: do not close clients solely for not sending commands over a period of time.
timeout 0

# Another example: set a 10-minute idle limit.
# timeout 600
~~~

If configured as **timeout 600**, Redis may close normal client connections that have been idle for over 600 seconds. Checks happen in a periodic loop, so do not expect closing down to exact millisecond precision.

Redis handles special client types according to separate rules, such as replication links, Pub/Sub clients, or clients blocked by blocking commands. Thus, do not assume every connection type is cut at the exact same **timeout** threshold. Verify behavior in a test environment for your specific Redis version and connection type.

**When should you use timeout 0?** When applications use long-lived connections or a connection pool that manages reuse, reconnection, and discarding broken sockets. This is usually the least surprising option when applications have long quiet periods.

**When should you use a positive timeout?** When a system creates many ordinary clients that get abandoned, or operational policy requires reclaiming idle connections. Pick a value large enough relative to real usage cycles and ensure applications handle Redis actively closing connections.

### 2.2. Interaction with Connection Pools

Suppose 20 Java application instances each keep 8 connections to one Redis node. During low traffic, sockets in the pool may stay idle for several minutes. With **timeout 60**, if the pool neither validates nor recreates connections, the next borrow may fail with a closed-socket error.

Appropriate measures include:

1. Avoid creating a new Redis client or connection per HTTP request. Use library-managed connection lifecycles.
2. When **timeout** is positive, review connection validation before borrowing, auto-reconnect, eviction of broken connections, and pool idle eviction settings.
3. Do not set the Redis server idle timeout equal to query execution timeout. Those are two separate concerns.
4. For Pub/Sub, Streams consumers, or blocking operations, test connection behavior separately because long intervals may occur with no commands sent from the client side.

In **CLIENT LIST**, the **idle** attribute shows how many seconds the client has had no recent interaction as tracked by Redis; combine it with **age** (connection age) and **flags** to investigate clients holding long-lived but mostly inactive connections.

## 3. Configuring `tcp-keepalive`: Checking Connections at the TCP Layer

### 3.1. Mechanism

~~~conf
# Enable TCP keepalive with a 120-second interval.
tcp-keepalive 120

# Disable TCP keepalive setup from Redis.
# tcp-keepalive 0
~~~

When enabled, Redis activates the OS TCP keepalive mechanism on eligible sockets. After a period with no data transmitted, TCP can send probe packets and wait for a response. This helps:

- Detect connections to clients that vanished before the application noticed.
- Reduce cases where routers, NATs, firewalls, or load balancers drop TCP connection state simply due to prolonged silence.
- Clean up resources of dead connections once TCP probing confirms the peer no longer responds.

**Do not interpret tcp-keepalive 120 as Redis guaranteed to drop dead sockets after exactly 120 seconds.** When probing begins, probe intervals, retry counts, and total failure-detection time depend on the operating system and how Redis configures socket options. Failure detection time is typically longer than the configured value.

TCP keepalive also **does not guarantee** connections survive every proxy: some middleboxes count idle time differently, close sessions by hard limits, or do not treat probes as valid traffic. Always test along the real network path.

### 3.2. Interaction with `timeout`

Suppose a client stays connected on the network without sending a Redis command for 10 minutes:

| Configuration | Observable Behavior |
| --- | --- |
| **timeout 0**, **tcp-keepalive 120** | Redis does not close for idle; TCP may send probe packets while the connection is quiet. |
| **timeout 180**, **tcp-keepalive 60** | TCP probes while idle, yet Redis can still close normal clients after more than ~180 seconds without Redis interaction. |
| **timeout 600**, **tcp-keepalive 0** | Redis applies the 600-second idle policy; Redis does not actively enable TCP keepalive on sockets via this setting. |

If a proxy drops connections after 120 seconds without TCP packets, setting **tcp-keepalive 300** is too late. Check proxy policies before picking a value and test across network gear. To guarantee an application session stays active, add an application-level heartbeat such as **PING** if needed; that sends an actual Redis command, unlike TCP keepalive.

### 3.3. What Role Does the OS Play?

To inspect behavior on Linux, you can check:

~~~bash
# Default OS keepalive values.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes

# Inspect sockets; permissions and visible details depend on environment.
ss -tan
~~~

Some Redis versions set per-socket keepalive options directly, so the system-wide sysctl values above are **not necessarily the thresholds applied to Redis sockets**. Never change host-wide sysctl values just to work around a Redis setting without diagnosing the root cause.

## 4. Configuring `maxclients`: Limiting Concurrent Connections

### 4.1. What Does `maxclients` Control?

~~~conf
# Example capping concurrent client connections at 2,000.
maxclients 2000
~~~

Once the limit is reached, Redis rejects additional new clients; the client side may receive **ERR max number of clients reached** or see the connection closed, depending on how the client library surfaces errors. The **rejected_connections** statistic helps detect rejections caused by exceeding the client cap.

**maxclients is not requests per second**, nor the number of Redis commands running simultaneously. One live connection can execute many commands over time; an idle connection still consumes a client slot. Increasing connection count does not automatically increase throughput.

The effective limit also depends on the Redis process's **file descriptor** limit. Redis needs descriptors for clients as well as internal operations, so it cannot allocate the entire open-file limit solely to clients. If the OS provides too few descriptors, Redis may lower the usable limit at startup or refuse raising the parameter. Read startup logs to see the actual active cap.

### 4.2. Sizing Capacity by Application

Estimate connections **per Redis node**:

**Expected connections = sum (application replicas × connections to that node per replica) + tooling/monitoring connections + headroom.**

Example system:

- 24 Java application pods, each opening up to 12 connections to the same Redis node: **24 × 12 = 288**.
- 20 connections from monitoring tools, operational scripts, and other apps: **20**.
- Add 50% headroom for rolling deployments, reconnect storms, or traffic spikes: **(288 + 20) × 1.5 = 462**.

From this calculation, a threshold above 462 makes sense; **maxclients 1000** or **2000** could both suffice for this example if resources allow. The exact threshold must be based on observed load and growth plans. In Redis Cluster, calculate separately per node or shard because each node receives its own connections.

Do not raise **maxclients** indefinitely: sockets, per-client structures, input/output buffers, TLS state, and connection management all consume RAM, CPU, or OS resources. In particular, Pub/Sub clients or slow readers can accumulate large output buffers; output buffer caps are managed by a separate policy such as **client-output-buffer-limit**.

### 4.3. Process File Descriptor Limits

On Linux, inspect the actual limit of the Redis process. If Redis runs under systemd, check the **LimitNOFILE** property of the corresponding service:

~~~bash
# Service name may be redis-server, redis, or environment-specific.
systemctl show redis-server -p LimitNOFILE
~~~

In an environment you administer, an example systemd drop-in override is:

~~~ini
[Service]
LimitNOFILE=65536
~~~

Place this inside the override for the right service (e.g., opened with **sudo systemctl edit redis-server**), then reload and restart the process per operational procedures. systemd's **LimitNOFILE** applies to the service process; running **ulimit -n** in a login shell is not enough to infer the limit Redis actually runs with.

OS limits, container/orchestrator policies, and real hardware resources must be compatible before raising **maxclients**. With managed Redis, adjusting file descriptors or client caps may belong solely to the provider.

## 5. Sample Configuration and Safe Rollout

Suppose a system has several Java services using long-lived connections, with apps handling reconnects and needing sessions preserved across network gear. A **reference** configuration in **redis.conf**:

~~~conf
########################################
# Connection management - example, not mandatory values
########################################

# Applications manage pooling and reconnection themselves.
timeout 0

# Probe connections at TCP layer; verify proxy/NAT policies.
tcp-keepalive 120

# Based on server capacity and expected total pool sizes.
maxclients 2000
~~~

If you want to actively reclaim ordinary clients idle for over 10 minutes, replace **timeout 0** with **timeout 600**, and review connection pool settings accordingly.

There are two paths to apply configuration:

**Persistent configuration:** edit the official configuration file or deployment parameters loaded by Redis at startup, then apply through the service's rollout process. In containers or managed Redis, the configuration source may be a manifest, command line, or control panel; edit at the actual source of truth.

**Runtime change:** use **CONFIG SET** (when the ACL account has permission and the Redis version supports that parameter). Example in a test environment:

~~~bash
redis-cli CONFIG SET timeout 600
redis-cli CONFIG SET tcp-keepalive 120
redis-cli CONFIG SET maxclients 2000
~~~

**CONFIG SET** alters running values but may not survive a restart. **CONFIG REWRITE** can write settings back to the file when Redis was started with a writable config file and the command is permitted; in platform-managed services, do not rely on it in place of the official configuration source. Never alter connection limits directly in production without first verifying descriptor capacity and application impact.

## 6. Inspecting Actual Configuration and Metrics

Run these commands with an account having appropriate operational permissions in the target environment:

~~~bash
redis-cli CONFIG GET timeout
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET maxclients

redis-cli INFO clients
redis-cli INFO stats
redis-cli CLIENT LIST
~~~

If Redis enforces authentication or TLS, configure **redis-cli** with the appropriate connection flags; avoid entering passwords directly on the command line where they get stored in shell history.

| Metric / Attribute | Where to Check | Interpretation |
| --- | --- | --- |
| **connected_clients** | **INFO clients** | Number of clients currently connected to Redis at query time. |
| **rejected_connections** | **INFO stats** | Total connections rejected since counters initialized; watch the rate of increase over time. |
| **total_connections_received** | **INFO stats** | Total connections accepted during counter lifetime; unusually rapid growth may indicate constant connection churn. |
| **age**, **idle**, **flags**, **name**, **addr** | **CLIENT LIST** | Investigate which clients hold sockets longest, sit idle, or belong to special client groups. |
| **maxclients** | **CONFIG GET maxclients** | Threshold currently enforced by Redis; compare against client counts and OS resources. |

For instance, **connected_clients = 950**, **maxclients = 1000**, and steadily climbing **rejected_connections** signals a need to review limits and connection creation behavior. Conversely, **connected_clients = 100** while a read command times out does not indicate Redis is out of connection slots; inspect latency, networking, buffers, and client timeout settings.

### Quick Diagnostic Workflow

1. Identify whether errors happen **on new connections**, **after an idle period**, or **while commands are running**. These three cases usually have different causes.
2. Read **CONFIG GET** to verify actual active settings rather than assuming from a file thought to be in use.
3. Measure **connected_clients** and the growth rate of **rejected_connections** during errors; correlate with deploys, pod scaling, and failovers.
4. Use **CLIENT LIST** to inspect connection age, idle duration, and client type. Combine with application logs, Redis logs, and proxy/load-balancer metrics.
5. When tuning, test in staging with an equivalent network path; change one group of parameters at a time and monitor reconnect rates, errors, and latency.

## 7. Distinguishing Redis-Side Timeouts from Java-Side Timeouts

A Redis client in Java typically maintains several separate timers:

| Type | Where Configured | Meaning |
| --- | --- | --- |
| **Redis timeout** | Redis server | Ordinary clients inactive for too long may have their connection closed. |
| **Redis tcp-keepalive** | Redis server / TCP socket | OS probes the socket at the TCP layer. |
| **Connect timeout** | Java library / framework | Maximum wait time to establish a connection. |
| **Command/read timeout** | Java library / framework | Maximum wait time for the application to receive a Redis operation's result. |
| **Pool wait timeout** | Connection pool | Wait time to borrow an available connection when the pool is exhausted. |

For example, in a Spring Boot application using Spring Data Redis and Lettuce, common properties are:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      connect-timeout: 2s
      timeout: 3s
      lettuce:
        pool:
          max-active: 8
          max-idle: 8
          min-idle: 0
~~~

This is an **application-side configuration example**; it does not set Redis server's **timeout**, **tcp-keepalive**, or **maxclients** parameters. Pool settings apply depending on whether pooling is enabled and the pooling library is present; in many cases Lettuce shares a thread-safe connection without needing a large pool per component. Property names should also be verified against your Spring Boot version.

Total real connections multiply with application replicas, number of Redis nodes accessed, independent pools, and sidecar/auxiliary services. If 40 pods each declare **max-active: 50** and fill their pools against a single node, theoretically around **2,000 connections** could originate from that application group alone. Optimize connection usage and pool count before simply increasing **maxclients**.

## 8. Common Configuration Errors

| Symptom | Possibilities to Check | Priority Action |
| --- | --- | --- |
| First command after several idle minutes fails with "connection reset/closed" | Positive Redis **timeout**; proxy/NAT dropped session; pool reused stale socket | Check Redis timeout, proxy idle policy, and client validation/reconnect behavior. |
| Silent connections drop after a fixed interval behind a load balancer | Middlebox idle limit; **tcp-keepalive** too long or ineffective through that device | Check device timeout and test appropriate TCP keepalive / app-layer heartbeat. |
| "max number of clients reached" when scaling pods up | Total connections hit **maxclients**; pools opening too many connections | Check **connected_clients**, **rejected_connections**, pool sizing math, and OS limits. |
| Raising **maxclients** fails or Redis lowers the cap itself | Insufficient file descriptors for the Redis process | Check process/container limits, startup logs, and internal resource requirements. |
| App reports command timeout while Redis has spare client slots | Slow commands, network, queueing, system latency, or client timeout set too low | Investigate latency, heavy commands, CPU load, network, and Java client timeouts. |
| Values revert after restart | Applied only via **CONFIG SET**; edited wrong file or overwritten by platform | Update the actual startup configuration source and verify with **CONFIG GET**. |

Two extra notes when analyzing incidents:

- **tcp-backlog** is the listen backlog of TCP connections waiting to be accepted, distinct from **maxclients**, which is the number of concurrent clients Redis permits. A sudden burst of new connections can hit backlog or network limits even while **connected_clients** remains low.
- **client-output-buffer-limit** bounds output buffer growth for certain client classes, not total connection count. Clients reading data too slowly may be disconnected for exceeding output buffer limits even when **timeout 0**.

## 9. Controlled Practice Lab

Run in an isolated local or staging Redis instance. The goal is to distinguish Redis idle disconnection, TCP keepalive, and connection caps:

**Step 1 — Capture baseline metrics.** Run **CONFIG GET** for all three parameters, **INFO clients**, and **INFO stats** before editing anything.

**Step 2 — Observe timeout.** Try **CONFIG SET timeout 30**, open a regular connection, and leave it without sending commands for over 30 seconds. Inspect with **CLIENT LIST** from another admin connection and observe how the first client reacts. Some tools, including CLIs or Java libraries, automatically reconnect, so a subsequent successful **PING** is not enough to conclude the old socket stayed open.

**Step 3 — Observe TCP keepalive.** Set **timeout** back to **0**, try **tcp-keepalive 15**, and monitor socket activity on server/client using network tools. Do not expect TCP keepalive to create commands in Redis or alter key TTLs.

**Step 4 — Test client limit.** Pick a low **maxclients** value that still leaves room for your admin connection and any active lab services; open multiple independent clients in a controlled way and monitor **connected_clients** and **rejected_connections**. Before raising the limit back up, verify file descriptor limits.

**Step 5 — Restore.** Return all parameters to the recorded baseline values and re-verify with **CONFIG GET**. If testing on an instance with its own config file, make sure **CONFIG REWRITE** does not accidentally persist experimental settings.

### Self-Assessment Questions

1. Why does **tcp-keepalive 60** not prevent Redis from closing a normal client once **timeout 300** expires?
2. With 50 pods, each opening up to 16 connections to the same node, what additional connection sources must you account for before choosing **maxclients**?
3. **rejected_connections** increased, yet **connected_clients** has dropped since the incident: is that enough to conclude the server is still over the limit right now?
4. If Redis has **timeout 0** yet clients still disconnect after exactly 5 minutes, which layers along the network path would you inspect?
5. You changed **maxclients** with **CONFIG SET** and lost the value after restart: which configuration sources must you check?

Choosing these three parameters should be grounded in **application connection lifecycles**, **network and OS limits**, and **measured connections per Redis node**. Monitoring live metrics after changes helps catch rapid reconnect loops, connection exhaustion, or excessive unused sockets early.
