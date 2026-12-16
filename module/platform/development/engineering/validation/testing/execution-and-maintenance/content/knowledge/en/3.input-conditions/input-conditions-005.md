# Checking Resources, Capacity, Connectivity, and System Limits

Before running a test cycle, the team needs to confirm that both the system under test and the test execution infrastructure have sufficient resources and can communicate with each other according to the intended configuration. A server that still responds to individual requests may run out of memory under concurrency; an API may function yet have an almost exhausted connection pool; a CI runner may lack disk space to store logs and artifacts. Without checking these conditions, teams risk mistaking environmental or infrastructure limits for product defects while producing irreproducible results.

Within test operations, **resource conditions** include CPU, memory, storage, I/O, bandwidth, connections, processes, threads, queues, quotas, and configuration limits. Checks must cover the path from the test execution host to dependent services, as well as the components used to generate load, store results, and collect evidence.

## 1. Objectives and Scope of Checks

Checking resources and system limits aims to answer four questions:

1. Do the required components have sufficient resources to execute the planned test scope?
2. Can the test execution machine connect to the right environment, port, protocol, and dependent services?
3. Which quotas, thresholds, pools, and configuration limits could block or degrade results?
4. Can the team observe conditions before, during, and after the run to separate product defects from infrastructure issues?

Minimum scope to inspect includes:

- **Test runner:** personal workstation, VM, container, agent, or CI runner executing tests.
- **Target system:** application, API, workers, database, cache, message broker, and related services.
- **Communication path:** DNS, routing, firewall, proxy, network policy, TLS, ports, and bandwidth.
- **Operational platform:** servers, container runtime, Kubernetes or cloud platform, OS, and shared resources.
- **Supporting systems:** storage for artifacts, logs, reports, test management, secret stores, and mock services.

A connectivity check from an engineer's laptop does not replace a check from the CI runner if tests actually run in CI. Each execution source may traverse different networks, proxies, DNS, access permissions, and resource limits.

## 2. Mapping Resources and Dependencies

Before measuring, list components along the test flow. For each component, record its role, deployment location, owner, dependencies, resource sources, and observation method.

| Component | Resources to Check | Connections/Dependencies to Verify | Suggested Evidence |
|---|---|---|---|
| Test runner/CI agent | CPU, RAM, disk, process/thread count, network | Runner to target system, registry, artifact store | Runner metrics, job logs, agent configuration |
| API/application | CPU, RAM, worker/thread pools, file descriptors, connection pools | Load balancer, DB, cache, internal services | Metrics, health endpoint, application logs |
| Database | RAM, CPU, storage capacity, IOPS, connection limits, locks | App to DB, replication, or storage | DB metrics, pool status, query logs |
| Cache | RAM, eviction, connections, throughput | App to cache, cluster nodes | Memory usage, hit/miss, eviction, connection count |
| Message broker/worker | Queue depth, disk, memory, consumers, lag | Producer, broker, consumer | Queue metrics, consumer lag, dead-letter queue |
| External services/sandbox | Quota, rate limits, timeouts, per-account quotas | DNS, TLS, endpoints, allowlists | Response headers, dashboards, integration logs |
| Artifact/log store | Capacity, quota, write speed, retention | Runner to storage target | Remaining space, upload results, retention config |

Diagramming the request path helps uncover missed bottlenecks. For instance, an ordering test may traverse runner → gateway → order API → database → message broker → notification worker. Checking only the order API's CPU without inspecting the DB connection pool or broker queue depth leaves the path under-verified.

Each dependency should have a stable identifier: environment name, hostname or service name, port, protocol, namespace, version, and owner. Do not write secrets, tokens, or passwords into diagrams or test check documents.

## 3. Checking CPU, Memory, and Execution Resources

### 3.1. CPU

CPU affects both application processing speed and the test runner's ability to generate load. Observe multiple aspects:

- Average CPU utilization and utilization across intervals; inspect both peaks and percentiles appropriate to test duration.
- Run queue, load average, or number of tasks waiting for CPU.
- CPU throttling when containers are constrained by quotas.
- CPU steal on VMs if the hypervisor is sharing CPU.
- Per-process or per-container utilization to identify which component consumes resources.

Low average CPU does not guarantee the system is unthrottled. A single-threaded workload can saturate one core while total CPU across a multi-core machine stays low. Containers can also be throttled by CPU limits even when the physical host has spare capacity.

### 3.2. Memory

Check available RAM, working set, heap usage, garbage collection, cache, swap, and container memory limits. Distinguish allocated memory from memory actively in use and memory reclaimable by the OS.

Signs requiring investigation include:

- Available memory steadily dropping during execution or failing to recover after tests finish.
- Rising swap, page faults, or prolonged garbage collection.
- Containers being OOMKilled or processes terminated by the OS.
- Heap, direct memory, or native memory growing beyond expectations.
- Test runners running out of RAM when spawning multiple parallel browsers, workers, or reports.

When inspecting containers, compare actual usage against the container's `memory limit` and namespace quota. Looking only at total host RAM can miss that a container has hit its own limit.

### 3.3. Storage and I/O

Check free disk space, inodes, read/write speed, IOPS, storage latency, and volume size limits. Tests can write many screenshots, videos, traces, reports, logs, downloads, or temporary files; capacity must therefore account for artifacts generated during the cycle plus headroom.

A disk with free space yet high I/O latency can still slow tests down or cause timeouts. Conversely, inode exhaustion can prevent file creation even when ample byte capacity remains. Check the runner volume, temporary directories, CI workspace, database volumes, and artifact storage locations.

### 3.4. Processes, Threads, and File Descriptors

Each connection, socket, open file, or worker consumes OS or runtime limits. Check:

- Process and thread limits for the account, container, or system.
- Open file descriptor/socket limits per process.
- Number of open TCP connections, `TIME_WAIT` states, and available ephemeral source ports.
- Thread pools, worker pools, and queued task counts.
- PID limits or container `pids.max` where applicable.

When running parallel browser automation, each browser or context can spawn numerous processes and files. Increasing worker count without checking these limits can cause the runner to fail before the target system experiences meaningful load.

## 4. Checking Capacity and Serving Capability

Capacity is the amount of resources or traffic a component can serve under defined conditions. There is no single fixed capacity number across all environments: capability depends on configuration, data, request complexity, caching, version, background load, and downstream dependencies.

### 4.1. Defining Expected Load

Before running, translate the test plan into measurable quantities:

- Concurrent users or virtual users.
- Requests/transactions per second and distribution by endpoint or business flow.
- Request/response sizes and data to read/write.
- Run duration, ramp-up time, steady-state hold duration, and ramp-down.
- Read/write ratio, expected cache hit rate, and generated background tasks.
- Number of concurrent test workers, browsers, shards, or CI jobs.

Do not use virtual user counts alone to describe load. Two scenarios with the same user count can produce different RPS due to think time, response time, and request generation patterns.

### 4.2. Estimating Concurrency Using Little's Law

In a stable system, Little's Law gives the approximate relationship:

\[
L = \lambda \times W
\]

Where:

- **L** is the average number of requests in the system.
- λ is the average throughput (requests/second).
- **W** is the average time a request spends in the system (seconds).

Example: if a flow has a throughput of 40 requests/second and an average response time of 0.35 seconds, the average number of requests in flight is approximately 14. This is a steady-state estimate, not a maximum concurrency ceiling. When latency rises, backlogged requests can increase accordingly and put pressure on thread pools, connection pools, or queues.

### 4.3. Calculating Headroom

Headroom is the remaining capacity after subtracting observed usage. For a resource with finite capacity:

\[
\text{Headroom} = \text{Capacity} - \text{Peak observed usage}
\]

\[
\text{Headroom (\%)} = \frac{\text{Capacity} - \text{Peak observed usage}}{\text{Capacity}} \times 100
\]

Illustrative example: a volume with 200 GB capacity and 130 GB expected peak usage has 70 GB of headroom, or 35%. The team needs to decide adequate reserve capacity given the growth rate of logs, data, and artifacts over the cycle. A reserve percentage acceptable for a short test may be insufficient for a long soak test.

For CPU, RAM, connections, and IOPS, examine short-term spikes, trends over time, and throttling/timeout thresholds. Do not conclude from a single sample.

### 4.4. Identifying the First Bottleneck

Flow capacity is typically bounded by the weakest component along the path. An API may accept more requests than the database can process; queues or connection pools will then accumulate. Evaluate each tier and distinguish measured limits, configured limits, and vendor-published limits.

| Tier | Capacity Metric | Saturation Symptoms |
|---|---|---|
| Runner | Concurrent workers, CPU, RAM, network | Load generation stops scaling with config, local test timeouts |
| Gateway/API | RPS, latency, worker/thread pools | 429, 5xx, growing queues, exhausted thread pools |
| Database | Connections, query throughput, IOPS, lock waits | Pool acquire timeouts, lock waits, slow queries |
| Cache | Ops/second, memory, hit ratio | Rising evictions, rising latency, connection errors |
| Broker | Messages/second, queue depth, consumer lag | Continuously growing queues, consumers falling behind |
| Storage | Throughput, IOPS, latency, free space | Slow writes, disk pressure, file creation failures |
| External API | Quotas, rate limits, concurrency caps | HTTP 429, quota exhausted, throttled requests |

## 5. Checking Connectivity Along the Exact Path

Connectivity must be verified from the actual execution source to the actual target. A successful ping shows only that a form of IP connectivity responds; it does not prove DNS, TCP ports, TLS, application authentication, or access permissions are right.

### 5.1. DNS and Routing

- Hostnames resolve to the expected addresses in the test execution environment.
- Container/CI resolvers, search domains, and DNS policies work.
- Routing paths to the target network exist; VPNs, proxies, or private endpoints are properly configured.
- Firewalls, security groups, and network policies permit the exact source–destination–port flow.

If a laptop resolves a hostname to an internal address while the CI runner uses a different DNS, tests may hit the wrong endpoint or fail to resolve. Record the hostname and resolution output along with the check timestamp.

### 5.2. TCP Ports and TLS

Verify that required ports can establish connections from the runner. Then verify TLS: hostname in the certificate, certificate chain, expiration, SNI, protocol version, and CA trust configuration. Do not bypass certificate validation to make tests pass; if the environment uses an internal CA, install trust according to environment procedures.

### 5.3. HTTP/API and Authentication

Check the health endpoint or a permitted lightweight request, then verify:

- Right base URL, path, HTTP method, and API version.
- Expected status code and response schema.
- Test account authentication, roles, and scopes.
- Headers, proxies, and correlation ID mechanisms.
- Timeouts, retries, and request limits applied properly.

Do not use a simple health endpoint to conclude all functions are ready. A health check may confirm only that the process is alive (liveness), whereas readiness must reflect the ability to serve required requests and mandatory dependencies.

### 5.4. Databases, Caches, and Brokers

Beyond opening a TCP port, verify handshakes, authentication, least-privilege permissions, and read/write operations matching the test scope. Check pool acquisition timeouts, connection limits, replica status, cluster membership, consumer groups, and queue routing if those components are used.

For shared data stores, verify the environment-appropriate namespace/schema, tenant, database, or queue. Connecting successfully to the wrong environment can cause dangerous results and corrupt data.

## 6. Common System Limits

Limits can reside in the OS, runtime, container, orchestration platform, database, gateway, or external services. Record both current values, configured values, applicability scope, and how the system behaves when hitting the limit.

| Limit Type | Example | Symptoms When Hit | What to Check |
|---|---|---|---|
| CPU quota | Container CPU limit | Throttling, rising latency despite free host CPU | CPU requests/limits, throttled time |
| Memory limit | Container memory limit, max heap | OOMKilled, process restarts, prolonged GC | Working set, heap, native memory, limits |
| Process/PID | PID quota, process limit | Cannot spawn new processes/threads | Current PIDs, pids limit, thread counts |
| File descriptor | `ulimit -n`, descriptor limit | Too many open files, cannot open sockets/files | Limit and active descriptor count |
| Socket/port | Ephemeral port range, connection tracking | Bind/connect failures, excessive `TIME_WAIT` | Port range, socket states, NAT table |
| Connection pool | DB/API pool max | Acquire timeouts, queued requests | Pool size, active/idle/pending, timeouts |
| Database | Max connections, locks, statement timeouts | Connection rejected, lock waits, canceled queries | Server limits, reserved slots, other workloads |
| API quota | RPS, burst, daily quota | HTTP 429, quota exhausted | Per-key/tenant limits, reset windows, Retry-After |
| Queue | Max queue length, message size | Publishes rejected, growing backlog | Queue depth, consumer lag, retention |
| Storage | Volume quota, inodes, IOPS | No space left, slow writes, upload failures | Bytes, inodes, latency, throughput |
| Payload/request | Body size, header size, timeouts | 413, 431, 408, or closed requests | Gateway, proxy, app limits and timeouts |
| CI concurrency | Jobs/agents/parallel slots | Queued jobs, runners not allocated | Quotas, concurrency settings, queue wait times |

Some limits apply per account or tenant rather than system-wide. For example, a sandbox API may share quotas across teams; a test runner increasing concurrency might consume another team's quota. Ask the service owner about shared quotas and reset windows before running.

### 6.1. Connection Pools and Timeouts

Pool sizing must be evaluated alongside replica and process counts. If each replica has a max pool of 30 connections and there are 4 replicas, the application can request up to 120 connections to the DB. Add other services, background jobs, admin tools, and reserves to compare against the DB limit.

Do not raise pool sizes arbitrarily. Too large a pool can overload the DB; too small a pool can queue requests even when the DB has spare capacity. Observe active, idle, pending, acquire wait, and connection lifetimes.

Timeouts across tiers must relate sensibly. If a client timeout is shorter than valid server processing time, the client may drop the request while the server keeps working. Retries without backoff can amplify load on an already overloaded service. Use bounded retries with backoff and jitter per policy; log both the first attempt and retries.

### 6.2. Rate Limits and Quotas

Distinguish instantaneous rate limits, burst limits, per-minute/hour/day quotas, and concurrency caps. Check response headers or dashboards to learn how quotas are calculated and when they reset. When encountering HTTP 429, save the status, relevant headers, timestamp, and request ID; do not repeatedly blast requests trying to push past the limit.

If the goal is testing rate-limit behavior, include that scenario in the plan and use an authorized environment/account. If the goal is normal functional testing, ensure expected load stays within granted quotas.

## 7. Practical Inspection Tools

Choose tools suited to your access permissions and operating system. The commands below primarily read state; service names, hostnames, ports, and paths must be replaced with values confirmed in the plan.

### 7.1. Linux/Container

```bash
# Filesystem capacity and inodes
df -h
df -i

# Memory and system load
free -h
uptime

# Open file descriptor limit of current shell
ulimit -n

# Socket and connection summary
ss -s

# DNS resolution
getent hosts api.test.example

# Check TCP port from the actual runner
nc -vz -w 3 api.test.example 443

# Check HTTP/TLS and response timings
curl -sS -o /dev/null -w 'status=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' https://api.test.example/health
```

In containers using cgroup v2, limit files can be read if permissions allow:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
```

A `max` value usually means no limit is set at that cgroup level; still check limits at parent levels or in the orchestration platform. Cgroup paths can vary by runtime and OS version.

### 7.2. Windows/PowerShell

```powershell
# Drive capacities
Get-PSDrive -PSProvider FileSystem

# Operating system memory info
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize, FreePhysicalMemory

# DNS resolution
Resolve-DnsName api.test.example

# Check TCP port from the actual test machine
Test-NetConnection api.test.example -Port 443

# HTTP connection to approved health endpoint
Invoke-WebRequest -Uri 'https://api.test.example/health' -Method Get -TimeoutSec 10

# TCP connection counts by state
Get-NetTCPConnection |
  Group-Object State |
  Select-Object Name, Count
```

These commands do not replace application or platform dashboards. For example, `Get-PSDrive` reports drive space visible from the host, not the quota of a remote artifact store.

### 7.3. Kubernetes

When cluster read access is available, these commands check resources and quotas at the workload/namespace level:

```bash
kubectl get pods -n test-namespace -o wide
kubectl top pods -n test-namespace
kubectl describe pod <pod-name> -n test-namespace
kubectl get resourcequota,limitrange -n test-namespace
kubectl get events -n test-namespace --sort-by=.lastTimestamp
```

Compare container `requests` and `limits` against actual usage. Check restart counts, OOMKilled, CPU throttling, pending pods, evictions, and related events. `kubectl top` depends on the metrics pipeline; missing numbers there do not prove a workload is not consuming resources.

Do not run commands that modify configuration, scale, or delete resources during preflight without an approved process. The goal here is collecting evidence for a Go/No-go decision.

## 8. Readiness Thresholds and Go/No-Go Criteria

Thresholds must be defined by the test plan, SLOs, system characteristics, and risk. No single CPU, RAM, latency, or headroom threshold fits every product. One system may tolerate high CPU during a short batch run, whereas an interactive service needs enough headroom to handle bursts.

Each gate should define measurement criteria, observation window, data source, verifier, and blocked scope when unmet.

| Gate | Condition to Confirm | Example Evidence |
|---|---|---|
| Runner | Sufficient CPU/RAM/disk and concurrency for planned workers | Runner metrics, disk free, CI queue |
| Target system | No abnormal saturation signs before running; quotas known | CPU/memory dashboards, throttling, restarts |
| Connectivity | DNS, TCP, TLS, auth, and endpoints work from the runner | Check output with timestamp and endpoint |
| Database/cache/broker | Pools, quotas, queues, and access permissions suffice for scope | Connection metrics, queue depth, DB status |
| Storage/evidence | Sufficient capacity and write permissions for artifacts/logs | Test upload, free space, retention policy |
| Monitoring | Dashboards/logs/traces available to observe core tiers | Dashboard links, alerts, correlation IDs |
| Scope safety | Expected load, environment, and execution window confirmed | Test plan and relevant approvals |

**No-go** applies when a mandatory condition is unmet—for example, the runner is nearly out of disk space, DB connectivity is unstable, quotas are unconfirmed, or a key dependency lacks observability. If an issue affects only one test group, the coordinator may narrow the remaining scope once independence is proven and the blocked portion is explicitly recorded.

**Conditional Go** is appropriate only when exceptions are permitted, impact is assessed, an authorized approver signs off, and how limitations are reported is agreed upon. Do not use exceptions to bypass safety, security, or environment authorization requirements.

## 9. Monitoring During Execution

Preflight is a point-in-time snapshot. Resources and connectivity can shift as load rises, concurrent jobs run, or data accumulates. Monitor throughout the entire cycle.

### 9.1. Establishing a Baseline

Before generating load, record baseline levels for CPU, RAM, disk, network, connection pools, queue depth, latency, and error rates. Without a baseline, the team struggles to tell test-generated load apart from pre-existing background load.

### 9.2. Ramping Load Controllably

For load or performance testing, use phases aligned with the plan:

1. Low-load smoke run to verify paths and correctness.
2. Stepwise ramp-up to observe where degradation starts.
3. Sustained steady-state hold long enough to expose memory, queue, or connection accumulation.
4. Ramp-down and recovery observation.

Record timestamps for each load step change to correlate with metrics and logs. Do not change multiple variables at once if the goal is isolating bottleneck causes.

### 9.3. Observing Relevant Metrics

- CPU usage, throttling, run queue, and CPU steal.
- Memory working set, heap, GC, swap, OOMs, and restarts.
- Disk free, inodes, IOPS, throughput, and I/O latency.
- Network throughput, retransmissions, connection errors, and latency.
- Active/idle/pending connections, pool wait, timeouts, and connection resets.
- Request rate, p50/p95/p99 latency, error rate, 429/5xx, and timeouts.
- Queue depth, consumer lag, retries, and dead-letter counts.
- Runner utilization, job queue time, worker count, and artifact upload duration.

Metrics must be time-synchronized across runners, applications, and dependent services. If clocks across machines drift significantly, causal analysis from logs may misorder events. Record timezone and timestamp sources in evidence.

### 9.4. Pause Conditions When Resources Degrade

Pause the affected scope upon signs such as OOM/restarts, repeated connection drops, quota exhaustion, uncontrolled queue growth, near-full disks, latency breaching safety thresholds, or the test runner failing to sustain stable load. Save state, metrics, logs, build, configuration, and load at the pause point. On shared environments, notify the owner before resuming any load-increasing activity.

## 10. Distinguishing Resource Failures from Product Defects

A timeout could result from slow application processing, an exhausted DB connection pool, an overloaded runner, DNS failure, or network disruption. To avoid jumping to conclusions, cross-check evidence on both client and server sides.

| Symptom | Possible Infrastructure/Resource Cause | Next Investigation Step |
|---|---|---|
| Test times out but app logs show no request | DNS, routing, firewall, TLS, or client failed to send | Runner logs, DNS, TCP, proxy, request ID |
| API latency rises alongside DB pool pending | DB connection pool or DB capacity | Pool metrics, DB connections, query/lock waits |
| 429 appears when increasing workers | Rate limit/quota or concurrency cap | Response headers, quota windows, tenant key |
| Runner slow while app metrics look normal | Runner CPU/RAM/disk or network from runner | Runner metrics, job queue, upload durations |
| Pod restarts/OOMKilled under load | Memory limit, leak, burst, or request sizing | Container memory, events, heap/GC, limits |
| Queue depth grows even though API returns success | Consumer capacity, worker pool, or downstream dependency | Consumer lag, worker health, downstream latency |
| Error occurs only in CI | Differences in DNS, proxy, secrets, quotas, or runner resources | Compare environment and runner/CI configurations |
| Error occurs only in parallel runs | Shared resources, locks, connection pools, or concurrency limits | Run sequential control check; monitor pools/locks/queues |

A practical investigation workflow is: pinpoint error timestamp and scope; locate request/correlation IDs; match client logs with gateway and server logs; inspect resources in that exact time window; then reproduce at lower load or in a control environment if appropriate. Do not exclude an error from reports simply because the environment showed signs of resource shortage; record the environment state and classify root cause using evidence.

## 11. Example: Preparing Order API Testing

A team plans to run 40 requests/second for 20 minutes via a CI runner. The order flow calls the order API, database, and message broker. The team checks as follows:

**Step 1 — Map load and dependencies.** Record worker counts, endpoint distribution, payload sizes, ramp-up time, and steady hold time. Confirm the runner executes inside a network permitted to reach staging; list API, DB, broker, and artifact store.

**Step 2 — Check runner.** Confirm CPU/RAM suffice for the load generator, disk suffices for logs/reports, and process/socket counts are nowhere near limits. Run a smoke request from the runner itself and verify artifact uploads work.

**Step 3 — Check connectivity.** Verify API DNS, TCP 443, TLS certificate, test account permissions, and health endpoint. Confirm DB/broker connectivity via the application or approved health checks; avoid ad-hoc writes to shared data.

**Step 4 — Check capacity.** Inspect API CPU throttling and memory limits, DB connection count, pool pending, queue depth, and consumer lag. Suppose the DB has a limit of 120 connections: 10 reserved for admin, 50 expected by other services, leaving up to 40 for the ordering app and 20 in reserve. This is an illustrative budget; the team must confirm actual figures and how connections add up across all replicas.

**Step 5 — Trial run and observe.** Start with smoke, then ramp load in agreed steps. If DB pool pending rises continuously and latency exceeds thresholds, stop ramping, save metrics and logs, and determine whether the limit sits in the pool, the DB, or a query. Do not enlarge the pool just to hide symptoms before understanding the root cause.

**Step 6 — Conclude.** Report achieved load, latency/error rates, resource utilization, hit limits, recovery time, and blocked tests. Conclusions apply strictly to the recorded build, configuration, data, environment, and load.

## 12. Preflight and Resource Record Template

The template below records pre-run state and links to the test cycle. Values are examples only; replace with data from the actual environment.

```yaml
test_cycle: "order-api-capacity-01"
timestamp: "2026-12-11T09:00:00+07:00"
source_runner: "ci-runner-staging-03"
target_environment: "staging"
baseline:
  build: "build-2026.12.11.3"
  commit: "a1b2c3d"
  configuration: "order-staging-v4"
planned_load:
  request_rate_per_second: 40
  duration_minutes: 20
  ramp_up_minutes: 5
resources:
  runner_cpu: "PASS - evidence link"
  runner_memory: "PASS - evidence link"
  runner_disk: "PASS - evidence link"
  application_cpu_memory: "PASS - evidence link"
  database_connections: "PASS - evidence link"
  broker_queue_capacity: "PASS - evidence link"
connectivity:
  dns: "PASS - evidence link"
  tcp_tls: "PASS - evidence link"
  application_auth: "PASS - evidence link"
  dependencies: "PASS - evidence link"
limits:
  api_quota: "confirmed - owner/reference"
  database_max_connections: "confirmed - source"
  runner_concurrency: "confirmed - source"
monitoring:
  dashboard: "link-or-reference"
  log_query: "link-or-reference"
decision: "GO | NO_GO | GO_WITH_EXCEPTION"
exceptions: []
owner: "test-lead"
approver: ""
```

Do not store secrets, tokens, or credentials in the template. Reference the secret store or permission management system if identifying which credentials were used is required.

## 13. Evidence to Retain and Traceability

To keep results reproducible, check records should contain:

- Test cycle/test run ID, build, commit, configuration, environment, and runner source.
- List of components, hostnames/services, ports, protocols, and dependencies checked.
- DNS/TCP/TLS/HTTP check results, timestamps, endpoints, and relevant correlation IDs.
- CPU, RAM, disk, I/O, network, connection pool, queue, and quota readings before/during/after the cycle.
- Request/limit/quota values, scope, verification source, and owner.
- Planned load, actual load, concurrency, ramp profile, and mid-run changes.
- Logs, metrics, traces, dashboard screenshots, and artifacts tied to failures or decisions.
- No-go events, pauses/resumes, exceptions, approval decisions, and corrective actions.

Use consistent timestamps, preserve failed results, and record whenever configuration changes. Protect logs and artifacts per data policy; strip or mask credentials and unnecessary personal data.

## 14. Operational Checklist

**Before running**

- [ ] Runner, target system, and dependent services mapped.
- [ ] Expected load, concurrency, duration, and scope confirmed.
- [ ] Runner CPU, RAM, disk, inodes, I/O, processes/threads, and sockets checked.
- [ ] Resources and limits of application, database, cache, broker, and storage checked.
- [ ] DNS, routing, TCP, TLS, authentication, and endpoints verified from the exact runner.
- [ ] Connection pools, rate limits, quotas, queue limits, and timeouts confirmed.
- [ ] Dashboards, logs, traces, access rights, and artifact storage verified working.
- [ ] Hard gates, thresholds, exceptions, and Go/No-go decision owner defined.

**During execution**

- [ ] Pre-load baseline captured and timestamps synchronized.
- [ ] Load ramped according to agreed stages.
- [ ] CPU, memory, disk, network, pools, queues, latency, and error rates observed.
- [ ] Throttling, OOMs, quotas, timeouts, and restarts recorded.
- [ ] Stop conditions trigger evidence capture and proper scope limiting.

**After running**

- [ ] Actual load and peak resource usage recorded.
- [ ] Recovery behavior and residual resource usage checked after load ends.
- [ ] Logs, metrics, traces, artifacts, and failure results stored properly.
- [ ] Product, runner, network, quota, and dependent-service failures distinguished with evidence.
- [ ] Conclusions specify the exact build, configuration, environment, load, and applicable limits.

## 15. Principles for Maintaining Test Quality

- **Check from the true source:** connectivity and permissions must be verified from the exact host or container running the tests.
- **Measure both sides:** monitor both the runner and target system to spot when the load generator becomes the bottleneck.
- **Know limits before hitting them:** record quotas, pools, timeouts, and owners before increasing concurrency.
- **Maintain adequate headroom:** reserve capacity for bursts, background jobs, logs, artifacts, and cycle duration.
- **Do not infer from a single metric:** correlate latency, error rate, queues, pools, and resources across the same time window.
- **Keep evidence history:** do not delete failed runs or retries; tie every result to a specific build and configuration.
- **Re-check after changes:** when scaling, switching runners, or altering network, pools, or quotas, re-run affected checks.

Checking resources, capacity, connectivity, and system limits is an integral part of preparing and operating a test cycle. When these conditions are measured, recorded, and monitored end to end, teams can generate stable load, classify failures more accurately, manage defects based on evidence, and keep CI/CD test suites reliable.
