# File Descriptor, Socket, or Port Exhaustion

A service may still have CPU, memory, and disk space available, yet remain unable to accept new requests because it has exhausted file descriptors, sockets, or connection ports. The application may fail to open files, fail to create sockets, fail to accept connections, or fail to establish outbound connections to dependencies. These failures typically emerge when traffic increases, connections are held too long, resources are not closed, pools are misconfigured, or the OS hits a limit.

Three related yet distinct concepts: a **file descriptor (FD)** is a handle a process uses to reference a file/socket/pipe; a **socket** is a network communication endpoint and usually occupies one FD in a process on Unix-like OSes; a **port** is a port number in a transport address. FD exhaustion, socket capacity exhaustion, ephemeral port exhaustion, and NAT/conntrack entry exhaustion can produce similar symptoms while requiring different diagnoses and recoveries.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, within the scope of resources and overload. It guides how to distinguish limits, detect leaks and exhaustion, design safe fault injection, measure SLIs/SLOs, and verify recovery once resources are released.

## 1. Distinguishing File Descriptors, Sockets, and Ports

| Component | What is it? | Common limits | Symptoms when exhausted |
|---|---|---|---|
| File descriptor | Number/handle in a process referencing a file, socket, pipe, event, or other resource | Per-process limit and system-wide file table | Opening files/sockets fails, often with `EMFILE` or `ENFILE` on Unix |
| Socket | TCP/UDP endpoint or internal socket | FDs, kernel memory, socket buffers, connection tracking, backlog, and runtime limits | Fails to create/accept/read/write connections in time |
| Local port | Port number in a local address/transport tuple | Bindable port range and tuples currently in use | `bind`/connect fails, often `EADDRNOTAVAIL` or `EADDRINUSE` depending on case |
| NAT/conntrack entry | Flow tracking state at host, gateway, or firewall | Conntrack/NAT table and timeouts | New connections dropped/rejected despite free FDs and ports in the process |
| Listen backlog | Queue waiting to be accepted on a listening socket | Configured backlog and OS limits | Slow connection setup, resets/drops, or client timeouts |

A TCP connection typically consumes one socket at each end and one FD in each process owning that socket on Unix-like OSes. However, a connection does not equal a dedicated port on each side: a TCP connection is identified by a tuple consisting of protocol, source IP/port, and destination IP/port. A server can serve many connections on the same local listening port.

Therefore, "running out of ports" usually does not mean the server exhausted its listening service ports. Rather, the client may have exhausted ephemeral source ports for a destination, a NAT gateway ran out of address translation ports, or a specific bind conflicted with an existing tuple.

## 2. File Descriptor Exhaustion

### 2.1. Per-Process and System-Wide Limits

On Unix-like OSes, each process has a limit on open FDs. The soft limit applies to the process; the hard limit caps how high the process can raise its own soft limit. In addition, the kernel enforces a system-wide file table limit. Thus two errors are commonly distinguished:

- `EMFILE`: the process has reached its own FD limit.
- `ENFILE`: the system-wide file table is exhausted.

Actual limits depend on the OS, service manager, container runtime, user limits, and how the process was launched. A shell showing a high `ulimit` does not prove a service started by systemd, a container, or an orchestrator shares that limit.

### 2.2. What Are FDs Used For?

FDs do not represent only regular files. A server process may hold:

- Listener sockets and individual client sockets.
- Database, broker, cache, and HTTP client connections.
- Log files, configs, certificates, and data files.
- Inter-process pipes and subprocess stdin/stdout/stderr.
- Event descriptors, epoll/kqueue handles, or other OS resources.
- Temporary files, upload streams, and files being processed.

A service with 2,000 connections does not necessarily use only 2,000 FDs. Total FDs also include listeners, logs, files, pipes, runtime handles, and other dependencies. Measure FDs per process and categorize them by resource type.

### 2.3. Leaks vs. Workload Peaks

FD count rising as workload rises can be normal when active connections/files increase proportionally. Leak signs typically show FD counts failing to drop after workload declines, or creeping upward across cycles even under steady traffic and concurrency.

Common causes:

- Opening files or sockets without calling `close()` in an exception branch.
- Failing to close HTTP client response bodies or streams.
- Connections not returned to their pool.
- Retries opening new sockets while old connections remain unclosed.
- Threads/processes retaining references that prevent cleanup from running.
- Subprocesses spawned without reclaiming pipes or process handles.
- File watchers, JAR/classloaders, or resource caches opening handles over time.
- Shutdown/redeploy failing to close listeners and clients in proper order.

Do not conclude a leak from a single snapshot. Observe the FD trend, growth rate, resource types, and return to baseline after load decreases.

## 3. Socket Exhaustion and Connection Lifecycle

A socket moves through multiple states. On a TCP server, the listener socket receives connection requests; the kernel completes the handshake and places the connection into a queue; the application accepts the connection, reads/writes data, and closes the socket. On a client, the application creates a socket, binds or selects a local port, connects to a remote endpoint, exchanges data, and closes the connection.

Reasons sockets are held too long:

- Keep-alive timeouts set too long relative to traffic and capacity.
- Client or server failing to close connections after errors.
- Requests hanging on a slow dependency while keeping sockets open.
- Stuck threads/async tasks unable to execute close or cancellation.
- Unbounded pools or pools not evicting stale connections.
- Half-open connections or disappeared peers with overly long detection timeouts.
- Retry storms creating many new connections while old ones still linger.

Socket exhaustion can occur before the FD limit is reached if kernel memory, socket buffers, connection tracking, or runtime limits run out. Conversely, a process can exhaust FDs even with modest network connections if it opens too many files or pipes.

## 4. Port Exhaustion: Ephemeral Ports, TIME_WAIT, and NAT

### 4.1. Ephemeral Source Ports

When a client makes an outbound connection without specifying a local port, the OS typically selects an ephemeral port from a configured range. A TCP connection to the same destination requires a valid unique tuple. If a client creates many short-lived connections, holds many tuples in states not yet reusable, or connects to destinations in a way that exhausts the port range, bind/connect operations can fail.

Port exhaustion commonly surfaces on clients or proxies creating many outbound connections. A server listener may remain healthy on a fixed port while clients run out of eligible local ports to connect to it.

### 4.2. TIME_WAIT

`TIME_WAIT` is a TCP state that retains a tuple for a period after one side actively closes a connection, in order to handle delayed segments and ensure protocol-compliant termination. Many short-lived connections can accumulate many `TIME_WAIT` entries.

Do not treat every `TIME_WAIT` as a leak or arbitrarily shrink `TIME_WAIT` duration. Inspect which side actively closes connections, connection reuse, ephemeral range, traffic rate, and OS semantics. Improper tuple reuse can cause issues with stale segments or new connections.

### 4.3. NAT and Conntrack Exhaustion

Gateways/NATs/firewalls often maintain per-flow state. A full conntrack table can drop or reject new connections even when processes are well below FD limits and local ephemeral ports remain free. This is a network-path limit, not necessarily an application issue.

When reporting port exhaustion, identify whether the bottleneck is the client ephemeral range, server bind namespace, NAT translation pool, conntrack table, or listen backlog. Do not collapse everything into a single "socket count" metric.

## 5. Listen Backlog and Accept Queue

A listening socket has a queue for connections waiting to be accepted by the application. If the application does not accept fast enough because thread pools are busy, the event loop is blocked, or the process lacks FDs, the queue can fill up. Clients see connect delays, resets, or timeouts even though the service port is still listening.

Distinguish:

- SYN/request queue: handles the handshake process per OS semantics.
- Accept queue: connections that completed the handshake and await the application calling `accept`.
- Application queue: requests already accepted and awaiting worker execution.

Increasing backlog can absorb brief bursts, yet does not fix the root cause if application accept/serve rate is lower than arrival rate. Large queues also increase wait time and mask overload.

## 6. Limits to Observe

To diagnose accurately, measure across every layer:

| Layer | Information to collect | Example observation sources |
|---|---|---|
| Process FD | Total FDs, soft/hard limits, FDs by type | `/proc/<pid>/fd`, process metrics, service limits |
| System file table | Allocated file handles and system limit | OS counters like `file-nr`/`file-max` on Linux |
| Socket | TCP/UDP states, established, close-wait, time-wait | `ss`, network stack metrics |
| Port | Ephemeral range, bind/connect failures | OS config and socket error logs |
| Conntrack/NAT | Current entries, maximum, insert/drop failures | Gateway/firewall metrics |
| Listen queue | Queue depth, overflows/drops | Socket diagnostics and kernel counters |
| Application pool | Active/idle/pending, acquire wait, timeouts | HTTP/database/broker client metrics |
| Runtime | Thread count, event-loop delay, blocked tasks | JFR, thread dumps, and runtime metrics |

Diagnostic commands must run with appropriate permissions and scope. For example on Linux:

```bash
ulimit -n
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
ss -s
ss -tan state time-wait
```

These commands are read-only. `ulimit -n` in a shell reports only the current shell's limit; to know a service's limit, inspect the live process or service manager/container config. Never base final conclusions on a single snapshot command.

## 7. Diagnostic Signs by Failure Type

| Symptom | Possibilities to check | Distinguishing evidence |
|---|---|---|
| Both file open and socket fail | Process/system FD exhaustion | `EMFILE`/`ENFILE`, FD count and limit |
| Only outbound connects fail | Ephemeral ports, conntrack, route, or dependency | Bind/connect errno, port range, conntrack metrics |
| Server stops accepting new connections | Accept queue, FD, event loop, or worker saturation | Listen queue, accept rate, FDs, and event-loop delay |
| FDs grow steadily after requests | Resource leak | FD slope, open file/socket types, post-load baseline |
| Many `CLOSE_WAIT` | Local app has not closed sockets after peer closed | Socket owner PID, connection lifecycle, and close path |
| Many `TIME_WAIT` | Many recently closed connections | Active closer, connection reuse, and churn rate |
| Pool acquire timeouts while FDs remain | Pool capacity or long-held connections | Active/idle/pending, lease duration, slow queries/requests |
| Clients dropped across gateway | NAT/conntrack or network path | Gateway counters, flow logs, and app socket states |

`CLOSE_WAIT` and `TIME_WAIT` carry different meanings. `CLOSE_WAIT` typically indicates the peer closed and the local application still needs to close its socket; sustained growth can signal a missed close path. `TIME_WAIT` is a normal TCP post-close state; large counts should be analyzed via connection churn rather than assumed to be a leak.

## 8. Connection Pool Management and Reuse

Connection pools cut connection setup cost and bound resources. However, an oversized pool can exhaust FDs/ports or overload a dependency; an undersized pool creates queues and timeouts even with spare capacity.

Parameters to manage:

- Maximum total connections and maximum per route/host.
- Minimum idle and idle eviction.
- Connection acquisition timeout.
- Connect timeout and response/read timeout.
- Keep-alive duration and maximum connection age.
- Idle/stale connection validation.
- Retry policy and retry count.
- Cancellation/close behavior when requests time out.
- Pool metrics: active, idle, pending, leased, max, and acquire latency.

Do not raise `maxConnections` as a cure-all for timeouts. If a dependency can only sustain 500 connections, a pool of 5,000 can shift overload downstream. Budget across total instances and pools:

\[
Total\ connections \approx Instance\ count \times Per\ instance\ pool\ limit
\]

Add administrative, health-check, background-worker, and other client connections to the budget. Autoscaling can rapidly increase total connections even when per-instance pool size is unchanged.

## 9. Java: Closing Resources Through Their Lifecycle

For files/streams/sockets, use `try-with-resources` to close resources when exiting the block, even upon exceptions:

```java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

For sockets:

```java
try (Socket socket = new Socket()) {
    socket.connect(remoteAddress, connectTimeoutMillis);
    socket.setSoTimeout(readTimeoutMillis);
    // Exchange data using bounded reads/writes.
}
```

In production code, connection pools usually manage lifecycles instead of creating a socket per request. When using HTTP clients, database drivers, or broker clients, follow the library's close/return API. For example, close the response body and return the connection to the pool after reading; close pools on application shutdown.

`try-with-resources` only covers resources within a lexical scope. It does not automatically close resources handed off to another component or stored in long-lived collections. Define clear ownership: which component acquires, which closes, and who is responsible upon cancellation/shutdown.

## 10. Timeouts, Cancellation, and Connection Leaks

A caller-side timeout does not automatically stop server work. If cancellation is not propagated to sockets, database queries, or async tasks, resources can remain held.

An end-to-end deadline should be budgeted across:

- Queue wait.
- Connection pool acquisition.
- DNS/connect/TLS handshake.
- Request/response I/O.
- Retries and backoff.
- Cleanup/cancellation.

Total budget must not exceed the caller's deadline. Upon timeout, close/cancel the operation per client semantics and release the connection/stream. Retries should reuse the same operation identity if side effects exist, while capping retry budget.

Monitor connection age and time-in-use. A pool with unusually long-lived active connections may reflect hung requests or unconsumed response bodies. Do not watch only active pool count; check hold times and why callers are waiting.

## 11. Backpressure and Resource Limits

When FDs/sockets approach limits, the system should throttle incoming work rather than letting all requests fail together:

- Bounded queues and concurrency limits.
- Admission control based on pool/FD headroom.
- Bulkheads isolating critical dependencies from background traffic.
- Load shedding for non-essential requests.
- Timeouts and cancellation to free resources.
- Circuit breakers when dependencies cannot accept more connections.
- Rate limits and retry budgets to prevent connection storms.
- Graceful degradation: controlled rejections or deferring non-critical tasks.

Admission control thresholds need headroom for listeners, logs, monitoring, health checks, and recovery. Do not wait until the exact OS limit to react; at that point the service may fail to open FDs required for cleanup or diagnostics.

## 12. Safe Fault Injection Design

FD/port exhaustion can break host administration if applied to the wrong scope. Inject faults only within isolated, reproducible test processes, containers, or network namespaces.

Before running:

1. Confirm exact process/container and isolated resource limits.
2. Use a test namespace or dedicated host; never alter global limits on shared machines.
3. Determine FDs needed for listeners, telemetry, cleanup, and health checks.
4. Lock in workload, fault duration, and stop conditions.
5. Ensure an administrative channel exists outside the process under test.
6. Record baseline FD/socket/port/pool metrics.
7. Prepare steps to stop the workload and restart the test process.

Never open massive connections against production endpoints or exhaust ephemeral ports on shared hosts. Never alter conntrack/global kernel limits on shared nodes for testing. Use network namespaces, container quotas, or controlled mock services.

## 13. Test Scenario Matrix

| Scenario | Condition setup in isolated environment | Behavior to verify |
|---|---|---|
| Low process FD limit | Run test service with a small per-process FD limit | Errors handled controlledly; no crash loops; resources closed |
| Per-request FD leak | Loop file/socket open operations with instrumentation | FD count stays bounded and returns near baseline |
| Connection pool exhausted | Hold connections in test dependency until pool hits max | Bounded acquire timeout; queue does not grow unboundedly |
| Unclosed sockets | Simulate peer close or exception paths | `CLOSE_WAIT` does not grow persistently; close path executes |
| Outbound connection churn | Generate many short-lived connections in test namespace | Ephemeral ports and `TIME_WAIT` observed; reuse/pooling works |
| Ephemeral port exhaustion | Constrain port range in test network namespace | Connect failures classified; retries do not create storms |
| Listen backlog pressure | Slow down accept rate on test server | Queue/overflow measured; readiness and backpressure accurate |
| Conntrack pressure | Use isolated network lab with separate limits | Gateway drops detected and not confused with FD exhaustion |
| Dependency slow/hang | Delay responses and hold sockets controlledly | Timeout/cancellation releases resources and pool recovers |
| Restart under load | Restart a test instance during in-flight connections | Safe request retries, old connections closed, pool rebuilt |

Do not combine multiple faults on the first pass when isolating causes. Run compound scenarios only after individual limits are understood and separate stop conditions are defined.

## 14. Workload and Measurement Phases

A test should include:

1. **Baseline:** steady load; record FDs, socket states, pools, port usage, and SLIs.
2. **Ramp-up:** step up concurrency/connection rate to find the saturation point.
3. **Fault window:** apply defined limit or leak pattern; continue workload.
4. **Saturation:** hold load briefly within safety bounds to observe backpressure and errors.
5. **Fault removal:** stop injector or leak-inducing workload; avoid blind manual state clearing.
6. **Recovery:** close resources, drain queues, re-establish connections, and watch FDs/ports stabilize.
7. **Post-recovery:** sustain load to verify no lingering leak or abnormal connection churn.

With open-loop workloads, record offered rate and achieved throughput. With closed-loop workloads, record concurrency and response time because throughput naturally drops as the system slows. The load generator must never become the bottleneck; monitor generator CPU, sockets, and scheduling delay.

## 15. Metrics, Logs, and SLIs/SLOs

### 15.1. Resource Metrics

- FD count per process and FD limit.
- System-wide file table usage.
- Socket counts by TCP state: established, listen, close-wait, time-wait, and related states.
- Outbound connect/bind errors by errno.
- Ephemeral port range and port allocation failures.
- Conntrack/NAT current entries, max, and drops.
- Listen queue depth/overflow and accept rate.
- Pool active/idle/pending/max, acquire wait, and timeouts.
- Thread/event-loop delay, worker saturation, and cancellation counts.

### 15.2. User-Facing SLIs

| SLI | Meaning |
|---|---|
| Request success/error rate | Ratio of user journeys served |
| p95/p99 latency | Tail impact as resources near exhaustion |
| Connection establishment success | Ability to establish new connections |
| Pool acquire latency/timeout | Time waiting for a pooled resource |
| Rejected/queued requests | Effectiveness of admission control and backpressure |
| Recovery duration | Time for resources and SLIs to stabilize |

SLOs must specify population, denominator, time window, and thresholds before testing. Illustrative example: 99.9% of critical-journey requests succeed during the test window; p99 stays within approved thresholds; once the fault clears, FDs/sockets/pools return to baseline envelope within the recovery objective. Actual targets depend on capacity and business contracts.

Do not track only total FDs. Metrics should break down by process/service and correlate with workload phases. Avoid putting individual remote IPs or FD numbers into high-cardinality metric labels; use sampled logs/traces for detailed investigation.

## 16. Recovery After Resources Are Released

Recovery is not simply raising limits. Identify root cause and confirm resources are genuinely reclaimed:

1. Reduce or stop the connection/file creation source per runbook.
2. Identify resource owners and distinguish leaks from legitimate workload.
3. Close/cancel expired requests, streams, or sockets per application semantics.
4. Drain or restart processes if needed and permitted; preserve in-flight operations per contract.
5. Verify FD counts, socket states, pools, and port allocations stabilize.
6. Reopen traffic in stages; monitor connection creation and reuse.
7. Reconcile acknowledged operations, timed-out/unknown requests, and side effects to prevent loss/duplication.
8. Monitor an extra post-recovery window to catch recurring leaks.

Raising `ulimit`, ephemeral port range, or pool size may ease symptoms without fixing a leak. Raising limits without accounting for memory/kernel overhead can destabilize the host or shift overload onto dependencies. Limit changes must be backed by a capacity model and validated separately.

## 17. Hands-On Example: HTTP Client Leaking Response Bodies

A Java service calls an Inventory API via an HTTP client. Each request opens a response, yet one error-handling branch fails to close the body. As traffic grows, connections are not returned to the pool, FDs and active connections climb steadily, and subsequent requests wait to acquire before timing out.

**Hypothesis:** when response bodies are always consumed/closed, the pool is bounded, and cancellation works, FD counts stay flat across a soak test; when fault injection exercises the error branch, resources are released and SLIs recover after the fault ends.

**Preparation:** record JDK/client version, pool config, per-process FD limit, workload profile, and baseline FD/socket/pool metrics. Every operation carries a request ID and trace ID.

**Workload:** hold arrival rate steady and step up concurrency. Track pool active/idle/pending, FD count, socket states, p99, and generator health.

**Fault:** slow responses or return errors to exercise the targeted exception branch in testing. Verify the fault reaches only the intended dependency; never blast connections at out-of-scope live services.

**Observation:** do FDs/sockets climb after each batch? Does pool pending grow continuously? Does `CLOSE_WAIT` accumulate? Do request timeouts close/cancel operations and return resources to the pool?

**Recovery:** stop the fault, wait for requests to finish/cancel, close lingering resources per runbook, and continue workload. Measure how long pools/FDs take to return to envelope and confirm no upward slope remains.

**Reconciliation:** acknowledged requests must have valid business outcomes; unknown requests are queried before retry; no duplicate side effects occur. If the service appears healthy yet FDs keep rising across cycles, the test has not PASSED.

## 18. FD/Socket/Port Exhaustion Test Plan Template

```yaml
connection_resource_experiment:
  experiment_id: java-http-client-resource-limit-01
  scope:
    environment: isolated_test
    service: approved_test_service
    dependency: controlled_http_stub
  limits:
    process_fd_limit: approved_test_limit
    connection_pool_max: approved_pool_size
    ephemeral_port_scope: isolated_network_namespace
  workload:
    model: open_loop
    offered_rate: approved_rate
    concurrency_steps: approved_steps
    duration: approved_window
    continue_during_recovery: true
  fault:
    type:
      - delayed_dependency_response
      - controlled_resource_retention
    fault_id: connection-resource-fault-01
    target: controlled_test_dependency
  measurements:
    - process_fd_count_and_limit
    - system_file_table_usage
    - tcp_state_distribution
    - connect_bind_error_rate
    - ephemeral_port_and_conntrack_usage
    - pool_active_idle_pending_and_wait
    - request_success_error_and_p99
    - resource_recovery_duration
  acceptance:
    no_unbounded_fd_growth: true
    pool_wait_within_slo: true
    resources_released_after_fault: true
    no_lost_or_duplicate_operation: true
  stop_conditions:
    - host_or_shared_namespace_impact
    - management_channel_at_risk
    - dependency_safety_threshold_exceeded
    - unexpected_data_integrity_violation
```

`approved_*` placeholders must be replaced with test environment limits. This template is not a configuration to exhaust host or production network resources.

## 19. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- The fault is verified on the exact process/namespace/dependency.
- The system detects or bounds resource exhaustion before causing an out-of-scope cascade.
- FDs/sockets/ports/pools are bounded and do not grow infinitely under workload.
- Timeouts, cancellations, and close paths release resources.
- Request paths meet SLIs/SLOs under approved fault levels or degrade per contract.
- Resources return to baseline envelope within the recovery objective.
- No lost or duplicate side effects occur; unknown operations are reconciled.
- Artifacts suffice to determine root cause, impact, and recovery.

**FAIL** when:

- An FD leak or socket leak grows continuously and renders the service unable to accept requests.
- Process/system limits are hit without backpressure or safe error handling.
- Port/conntrack exhaustion causes an outage exceeding SLO.
- Connection pools wait infinitely or retries trigger a connection storm.
- Resources are not reclaimed after the fault or recovery exceeds objectives.
- Data loss or duplicate side effects occur due to timeouts/retries.

**INCONCLUSIVE** when the fault cannot be verified, the generator fails to achieve load, telemetry is missing to distinguish FD/port/conntrack, or out-of-scope environment impact occurs; with no other mandatory violation verified.

Do not conclude PASS merely because the service finished restarting or limits were raised. Prove the root cause was addressed, resources no longer leak, and SLIs/data invariants recovered.

## 20. Stop Conditions and Safety

Stop conditions must be defined beforehand:

- Fault impacts outside the test process/container/network namespace.
- Host management, monitoring agents, or access channels risk losing FDs/sockets.
- Shared dependencies/NAT/conntrack are impacted.
- Error rates, queues, CPU, or memory exceed stop thresholds.
- Signs of lost operations or duplicate side effects appear outside test fixtures.
- Load generator or telemetry is no longer reliable.
- Fault cannot be stopped or test process cannot be safely recovered.

When stopping, abort the fault per runbook, shed load, preserve artifacts, and recover the test service. Never raise global OS limits or clear connection state on shared hosts to mask errors. Document unfinished test portions and classify as INCONCLUSIVE if evidence is insufficient.

## 21. Common Mistakes

- **Treating FDs, sockets, and ports as one resource.** Misses where the actual limit resides.
- **Checking only `ulimit` in a shell.** Services may run with different limits.
- **Treating `TIME_WAIT` as a leak.** Ignores TCP lifecycle and active closer semantics.
- **Ignoring `CLOSE_WAIT`.** Sockets may be waiting on the local application to close.
- **Raising pool/FD limits immediately on timeouts.** Can push overload onto the kernel or dependencies.
- **Not monitoring conntrack/NAT.** Clients can fail even with free FDs.
- **Measuring only connection count.** Misses pool pending, acquire wait, and connection age.
- **Failing to close response bodies/streams.** Resources remain held on error branches.
- **Timing out callers without canceling operations.** Sockets and workers stay occupied.
- **Using unbounded retries.** Creates connection storms when dependencies degrade.
- **Not testing recovery under load.** Fails to confirm whether pools and resources stabilize.
- **Not reconciling unknown operations.** Retries can produce duplicate side effects.

Exhausting file descriptors, sockets, or ports can prevent a service from opening files, accepting requests, or calling dependencies even when other resources look normal. Accurate diagnosis requires separating FD limits, socket lifecycle, ephemeral ports, `TIME_WAIT`, NAT/conntrack, backlog, and connection pools. Reliability tests must apply limits in isolated environments, sustain controlled workloads, observe resources per process and network path, then verify cleanup, SLIs/SLOs, and operation integrity post-recovery. Only when resources stabilize and user journeys recover does the team have proof that exhaustion is resolved rather than hidden behind raised limits or process restarts.
