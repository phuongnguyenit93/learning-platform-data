# Capturing Evidence Before Restarting

When Apache Tomcat slows down, stops responding, returns heavy 5xx errors, leaks memory abnormally, or shows signs of deadlock, **restarting the JVM** often restores service temporarily. However, a restart also wipes most live runtime state: thread stacks, lock contention, pool connections, cumulative in-process counters, in-memory session state, and traces of the failing process itself. If operators merely restart and declare the service “healthy again”, they miss the chance to identify the real root cause, letting the same incident recur.

The core principle of this lesson is: **prioritize service and user safety, while preserving volatile evidence before restarting whenever feasible**. Never prolong a severe user-facing outage just to capture a multi-gigabyte heap dump; equally, never restart blindly without recording timestamps, process identity, lightweight state snapshots, and existing logs when conditions allow.

The scope covers operating Tomcat as a Java servlet container: from Connectors/HTTP threads, Servlets, WAR apps, sessions, and JNDI DataSources to GC, native memory, reverse proxies, databases, Kubernetes, and alerting systems.

## Learning objectives

After this lesson, you will be able to:

- Explain why restarting erases critical categories of evidence.
- Choose **fast, minimal, or extended** capture tiers based on blast radius and time budget.
- Record a UTC timeline, Tomcat instance, JVM PID, versions, deployment metadata, and symptoms before altering state.
- Capture thread dumps with `jcmd` and distinguish platform-thread dumps from virtual-thread dumps.
- Capture CPU/memory/GC, file descriptors, TCP connections, Tomcat JMX, session, and JDBC pool snapshots.
- Collect Tomcat, access, GC, proxy, OS, database, and container logs spanning the incident window.
- Determine when an existing JFR recording is valuable and when **not** to trigger heap dumps or full GCs.
- Protect evidence containing personal data, JWTs, secrets, or internal class/method details.
- Perform controlled restarts/rolling recovery and **compare before–after** without assuming root cause was fixed.
- Write an incident record with evidence-backed hypotheses and long-term remediation plans.

## 1. Why evidence must be captured before restarting

A live JVM process holds diagnostic state that exists only while that process lives:

~~~text
Incident detected                    JVM Restart
       |                                  |
       v                                  v
  Failing Tomcat  -- capture -->     Fresh Tomcat
       |              |                   |
       |              +-- thread dumps    |   thread IDs, locks,
       |              +-- GC/heap         |   counters, connections
       |              +-- pool/FDs        |   and RAM state
       |              +-- logs/timeline   |   changed or lost
       v                                  v
  Root-cause evidence                 Only post-recovery aftermath remains
~~~

| Evidence | Before restart | After restart |
|---|---|---|
| Thread states, stack traces, lock owners/deadlocks | Reflects active failure | **Lost**; new JVM spawns fresh threads |
| Per-thread CPU (OS TID/NID), in-JVM GC history | Capturable/measurable | Process counters reset |
| Live heap, object retention references | Analyzable if captured | Old heap gone, unless dump already saved |
| JDBC pool, connection waiters, open sockets | Live state observable | Reinitialized; symptoms may vanish |
| Tomcat JMX request/error counters | Counts since prior boot | Typically reset to 0 |
| In-RAM `HttpSession` | Can be lost/altered | Persistence/cluster-dependent; recovery not guaranteed |
| Access/JULI/GC logs on durable storage | Likely present | Retained if volume/retention intact; may rotate/delete |
| Metrics, traces, proxy logs shipped centrally | Usually intact | Depends on retention and collector |
| Container/pod/host identity, `OOMKilled` reason | Present before replacement | New Pod gets a new UID; old events/logs can vanish |

**Never confuse “Tomcat restarted cleanly” with “root cause fixed”.** Restarting clears lock contention, accumulated leaks, hung requests, or wedged connections; once traffic returns, the bug can trigger again.

### 1.1. Restart, reload, and redeploy differ

- `systemctl restart ...` or restarting a container/pod: replaces the JVM process/PID and resets most process RAM state.
- `Manager /reload`: stops/starts one web application and swaps its webapp classloader; does **not** restart the entire JVM or Connectors.
- `Manager /stop` and `/start`: stops/starts a Context, potentially impacting app sessions.
- `Manager /undeploy`: can delete the WAR/app directory; **never** use it casually as a troubleshooting “refresh”.

Specify the exact planned change type in the incident ticket; lost state and evidence-capture steps differ across each.

## 2. “Restore service” and “preserve evidence” do not conflict

In real incidents, operators balance two goals:

1. **Safe recovery** to stop user impact.
2. **Preserving trustworthy evidence** to explain the failure and prevent recurrence.

There is no rigid rule that you “must always take three thread dumps and a heap dump before restarting”. Capture depth depends on severity, whether spare capacity/nodes exist, command risk, and security policy.

| Situation | Priority | Appropriate evidence |
|---|---|---|
| Severe outage, no healthy nodes left | Recover promptly after minimal snapshot if possible | UTC timestamp, PID, existing logs/metrics, **one** thread dump if JVM still answers |
| Multi-node, can drain failing node | Isolate bad node and capture cleanly | 2–3 thread dumps, OS/JMX snapshots, GC, logs, active JFR |
| Gradual slowdown, still serving | Sample rhythmically and compare to baseline | Per-thread CPU, heap/GC, pool waiters, p95/p99, proxy/DB |
| `OOMKilled`/dead process | No live JVM to attach | Previous container logs, existing crash/OOM files, kernel/cgroup metrics, events |
| Suspected secret leak/security forensics | Coordinate with security incident team | Capture only authorized data, minimize mutations, enforce chain of custody |

If a diagnostic action risks worsening service unavailability, **stop at minimal capture** and proceed with authorized recovery. Record explicitly which evidence was skipped and why.

### 2.1. Three suggested capture tiers

| Tier | Best suited for | Contents |
|---|---|---|
| A — Minimal | Urgent recovery | UTC timestamp, node/PID, alert/metrics snapshot, recent logs, one thread dump if feasible |
| B — Standard | Time available, one node stable | A + 2–3 spaced thread dumps, GC/JMX/OS snapshots, proxy/DB, sockets/FDs, active JFR |
| C — Deep | Isolated node or explicitly approved | B + heap histogram/dump, profiling, or starting new recording after resource review |

Tier C is **never** a default production step. Heap dumps can demand disk space matching heap size, induce major pauses, fill disks, or capture highly sensitive data.

## 3. Building a timeline and identifying the exact instance

Before running any state-changing command, record minimum context:

| Field | Simulated example | Purpose |
|---|---|---|
| Detection timestamp | `2026-11-28T10:12:31Z` | Align alerts, access logs, and traces |
| Environment/region | `prod/region-a` | Prevent acting on the wrong environment |
| Hostname/node/pod/container ID | `app-node-03`, `pod-uid-...` | Distinguish old vs. new nodes |
| Service/Context | `Tomcat /catalog` | Focus on the affected application |
| JVM PID and start time | `pid=18452`, `lstart=...` | Prevent attaching to the wrong process if PIDs reuse |
| Tomcat/JDK version | `Tomcat 11.x, JDK 21/25` | Determine compatible diagnostic commands |
| WAR release/image digest | `catalog build 2026.11.28-2` | Correlate with recent changes |
| Symptoms | `p99 rising, 502/504, busy threads 200/200` | Record observations, not premature conclusions |
| Impact scope | `1/4 nodes, checkout errors 15%` | Justify restart/drain decisions |
| Owner/approver | `incident commander, change ticket` | Auditability and handoff |

Record timestamps in **UTC ISO 8601**, because proxies, DBs, and app logs may use mixed timezones. If host clocks drift, note time skew/offset against monitoring rather than forcing uncertain timestamps to align.

### 3.1. Avoiding the wrong PID

A Linux host can run multiple Java processes: primary Tomcat, build tools, agents, or other services. Before invoking `jcmd`, verify the real PID from the service manager, process supervisor, or container namespace:

~~~bash
# ILLUSTRATIVE on Linux with systemd unit named tomcat.
# Substitute actual unit name and verify that PID is the Tomcat JVM.
systemctl show -p MainPID --value tomcat

# Record process metadata without printing full command line/env.
ps -p 18452 -o pid,ppid,user,lstart,etime,%cpu,%mem,rss,nlwp,stat,comm
~~~

`18452` is a hypothetical PID. **Never** run `jcmd 0 ...` to broadcast commands to every JVM or match vague class names when multiple processes could match. Avoid dumping `/proc/PID/environ`, `jcmd VM.system_properties`, or full command lines into evidence folders by default: they often contain passwords, tokens, JDBC URLs, and sensitive system properties.

### 3.2. Recording capture permissions metadata

Verify the Tomcat service account and operator account are authorized to perform diagnostic attaches. `jcmd` usually requires matching effective user/group with the target process and visibility in the same PID namespace. In containers, host PIDs and container-namespace PIDs differ—never assume one PID number applies across namespaces.

## 4. Capturing signals outside the JVM first

When the JVM barely responds, metrics from **load balancers, monitoring, OS, and DB** usually stay reachable. Capture snapshots:

- RPS, 4xx/5xx rates, p50/p95/p99 latency by node/route.
- Healthy/unhealthy backend counts, proxy connect/read timeouts, and retry counts.
- CPU, RSS, memory limits, swap, GC pause rates, and restart counts.
- Tomcat Connector busy/active threads, connection counts, request/error counters.
- JDBC pool active/idle/waiters, DB latency, lock waits, and backend connection counts.
- Network connections, file descriptors, and disk space/inodes.
- Recent changes around onset: WAR releases, JDK/Tomcat/config updates, certs, DB migrations, autoscaling.

Never save a dashboard screenshot lacking time range, timezone, queries, and node labels. Record **metric names, timestamps, node/instance, sampling step, and query definitions** so findings stay reproducible.

### 4.1. Checking URLs from outside

Example in an authorized environment:

~~~bash
# Record status and timing without sensitive tokens/cookies.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://app.example.test/catalog/health/ready
~~~

Never pass `-k`/`--insecure` as proof production TLS works. If health checks require auth, use authorized secret mechanisms without placing credentials in URLs or logs. Requests via the LB **do not** prove a single Tomcat instance is healthy; cross-check direct probes to **private backend IPs** from a trusted monitoring network where possible.

## 5. OS snapshot: CPU, RAM, I/O, and connections

On Linux, for a verified PID:

~~~bash
# Illustrative observation commands only; do not run blindly in production.
date -u '+%Y-%m-%dT%H:%M:%SZ'
uptime
free -m
vmstat 1 3
df -h
df -i

# Summary of Tomcat process state.
ps -p 18452 -o pid,user,lstart,etime,%cpu,%mem,rss,vsz,nlwp,stat,comm

# Per-OS-thread CPU. -b for batch mode and -n 1 to avoid looping.
top -H -b -n 1 -p 18452

# Host-wide TCP socket summary, not Tomcat alone.
ss -s
~~~

These commands have relatively low impact, yet remain topology-sensitive. Never leave unbounded `top` or `lsof` loops running during incidents. When `top -H` highlights a high-CPU TID, convert **decimal TID → hexadecimal `nid`** to locate it in HotSpot thread dumps:

~~~bash
# TID=18723 is an example, not the JVM PID.
printf '0x%x\n' 18723
~~~

Traditional thread dumps print `nid=0x...`. **`nid` is the OS/native thread ID**, not the application Java thread ID. On newer JDKs with virtual threads, not every virtual thread owns a dedicated OS TID; `nid` correlation applies primarily to platform/carrier threads.

### 5.1. Suspecting file descriptor exhaustion

Symptoms: `Too many open files`, inability to accept sockets, JDBC connect errors, or log files failing to open. Snapshot:

~~~bash
# FD limits for PID; depends on /proc read permissions.
cat /proc/18452/limits

# Count FDs only, without printing file paths/contents.
find /proc/18452/fd -maxdepth 1 -type l 2>/dev/null | wc -l
~~~

`find` may hit permission errors and reflects only a single instant. Never diagnose a leak from high FD count alone: compare against `Max open files`, traffic baselines, growth slope, and recovery once load subsides.

### 5.2. When disk/memory near limits

Prefer **not writing large dump files onto the same filesystem** at risk of filling up. When disk space is tight, write small snapshots to a separate protected volume or capture only centralized telemetry/metadata. Evidence collection must never worsen an outage by filling disks with logs, heap dumps, or artifacts.

## 6. Thread dumps: the most volatile and valuable evidence

A **thread dump** captures stack traces, thread states, and lock ownership at a moment in time. It is indispensable when Tomcat hangs, workers saturate, requests crawl, or deadlocks are suspected.

On HotSpot JDK 17/21/25, `jcmd` is standard:

~~~bash
# 18452 is a hypothetical PID; substitute your verified Tomcat JVM.
# Write dumps to a private path with restricted read permissions.
jcmd 18452 Thread.print -l > thread-1.txt
sleep 5
jcmd 18452 Thread.print -l > thread-2.txt
sleep 5
jcmd 18452 Thread.print -l > thread-3.txt
~~~

Why capture **2–3 spaced dumps**? A single dump may catch a thread legitimately waiting on I/O. Multiple dumps reveal:

- Identical stacks and locks across dumps → likely deadlock or long blocking.
- Same thread burning CPU spinning in one method → likely busy loop/CPU hotspot.
- Most Connector workers waiting on DB pools → downstream bottleneck, not a Tomcat Connector bug.
- Thread pool stays busy yet stacks advance rapidly → genuine processing load requiring capacity review.

**Not every `WAITING` or `TIMED_WAITING` thread is stuck.** Idle executor/selector threads normally wait; judge against thread role, throughput, `busyCount`, and duration.

### 6.1. Impact of `Thread.print`

JDK docs rate `Thread.print` impact as **Medium**, scaling with thread count. On JVMs holding tens of thousands of threads or already unstable, it adds noticeable pause/overhead. Never automate unbounded dump loops; take one snapshot first and additional ones only if safe.

~~~bash
# Check diagnostic commands/options actually supported on target JDK.
jcmd 18452 help Thread.print
jcmd 18452 help GC.heap_info
~~~

In some environments, attach is disabled, JRE images lack `jcmd`, OS permissions are restricted, or container namespaces differ. Record `ATTACH_UNAVAILABLE` rather than randomly altering permissions mid-incident.

### 6.2. Using `SIGQUIT` on Unix when attach fails

On Unix/Linux HotSpot, **`SIGQUIT`** asks the JVM to print a thread dump to its stdout/stderr stream:

~~~bash
# ONLY after verifying 18452 is the target HotSpot Tomcat JVM.
kill -QUIT 18452
~~~

`kill -3` equals `SIGQUIT` on matching Unix systems. Confirm where the process's stdout/stderr goes (systemd journal, `catalina.out`, or container stdout) **before** sending it, and note JVM vendors or custom signal handlers may differ. Never confuse it with `kill -9` (`SIGKILL`) or `kill -TERM`, which terminate the process instead of dumping threads.

### 6.3. When Tomcat Manager is available

Tomcat Manager's text API offers:

~~~text
/manager/text/threaddump
~~~

It returns a JVM thread dump over HTTP, useful when shell attach is blocked yet Manager is authorized. **Never open Manager or `manager-script` to the Internet solely for diagnostics**; require HTTPS, isolated credentials, and trusted management networks. This endpoint still does not replace OS per-thread CPU, heap, socket, or proxy logs.

## 7. Virtual threads on newer JDKs: avoiding incomplete dumps

Java apps can run **virtual threads** (JDK 21+) alongside platform threads; some executors/apps spawn thousands of virtual threads. Traditional `jcmd Thread.print` does not necessarily list **all unmounted virtual threads** as expected.

On JDK 21:

~~~bash
# The JVM writes to a path inside the JVM's own namespace/filesystem.
jcmd 18452 Thread.dump_to_file -format=json /secure/evidence/vthreads.json
~~~

Per Java 21 docs, `Thread.dump_to_file` writes platform and virtual thread snapshots in text or JSON, helpful for spotting thousands of I/O-blocked tasks. However, it omits full object addresses and lock/JNI/heap stats found in traditional HotSpot dumps. If lock contention is suspected, keep both `Thread.print -l` and `Thread.dump_to_file` where permitted.

**Never assume the operator's shell path matches the target JVM's path** in containers: running from the host writes inside the container's mount namespace. Verify the target directory exists, is writable, and has space beforehand.

## 8. GC and heap: separating diagnostic signals from state-altering actions

Memory symptoms span at least three layers:

| Layer | Symptoms | Initial evidence |
|---|---|---|
| Java heap | High old generation, continuous GC, `OutOfMemoryError: Java heap space` | Heap used/committed/max, GC logs, allocation rate |
| Native/off-heap | RSS climbs while heap stays steady, direct buffer/native leaks, metaspace/thread stacks | RSS, NMT if enabled, metaspace, thread/FD counts |
| Container/cgroup/OS | `OOMKilled` before JVM writes OOME | Memory limits, cgroup OOM events, kernel/pod events |

**High RSS does not automatically mean a heap leak**; low heap used does not guarantee the process cannot be `OOMKilled`. Container memory limits include native memory, thread stacks, direct buffers, and OS overhead.

### 8.1. Relatively lightweight JVM diagnostic commands

~~~bash
# Exact command names/impact vary by JDK/vendor and thread/heap size.
jcmd 18452 VM.uptime
jcmd 18452 VM.version
jcmd 18452 GC.heap_info

# jstat samples GC stats if bundled in the JDK.
jstat -gcutil 18452 1000 3
~~~

`GC.heap_info` and `jstat` show current heap/GC status; they do not replace heap analysis. Never call one 80% heap snapshot a leak: inspect **post-GC** trends, allocation rates, throughput, pauses, and load.

### 8.2. Native Memory Tracking requires startup flags

`jcmd 18452 VM.native_memory summary` yields useful data only if the JVM started with **Native Memory Tracking** enabled, e.g., `-XX:NativeMemoryTracking=summary` or `detail`. You cannot switch NMT on mid-incident and expect retroactive history.

~~~bash
# Run only when NMT is enabled and permitted; output can be sensitive.
jcmd 18452 VM.native_memory summary
~~~

NMT tracks only JVM-instrumented allocations—it omits third-party native library allocations. Cross-check NMT against RSS and OS metrics rather than relying on it alone.

## 9. Heap dumps and histograms: never part of default checklists

An HPROF heap dump can hold **passwords, tokens, cookies, personal info, request/session payloads, and confidential business data**. It can match full heap size, cause heavy disk I/O, and induce **major pauses**; some commands trigger full GCs.

HotSpot example:

~~~bash
# ILLUSTRATIVE HIGH-IMPACT COMMAND.
# Never run without approval and checking disk/PII/downtime impact.
jcmd 18452 GC.heap_dump /secure/evidence/tomcat-before-restart.hprof

# Heap histograms can also impact performance/GC.
jcmd 18452 GC.class_histogram
~~~

Per `jcmd` docs, `GC.heap_dump` carries high impact and normally triggers a full GC unless using documented flags like `-all`, yet `-all` changes which objects enter the dump. Never slap `-all` on blindly as a “harmless speedup flag”. Read `jcmd <pid> help GC.heap_dump` on your actual JDK and coordinate with JVM specialists/incident commanders.

### 9.1. When is a heap dump justified?

- Severe OOM/retained-memory bug unlikely to reproduce easily.
- Node is drained or spare capacity absorbs pauses, I/O, and downtime.
- Ample space on an isolated volume—never fill disks shared with logs or databases.
- Encrypted storage, strict ACLs, retention rules, and authorized analysts are ready.
- Confirmed capture will not worsen the live outage.

For most DB/ThreadPool 502/504 incidents, **thread dumps + JMX + proxy/DB metrics** are safer and far more informative than an immediate heap dump.

### 9.2. Never trigger full GCs casually

Tomcat Manager exposes `/manager/text/findleaks` to spot classloader leaks after stop/redeploy, yet docs warn it **can trigger a full GC**. Never treat it as a “lightweight” pre-restart check—especially avoid it on nodes already suffering severe latency.

## 10. Java Flight Recorder: capturing an already-running recording

**Java Flight Recorder (JFR)** captures GC events, CPU profiles, thread scheduling, lock contention, allocations, and exceptions per configuration. If a continuous recording was already running before the incident, dump it **before restarting**:

~~~bash
# Inspect existing recordings without starting a new one.
jcmd 18452 JFR.check

# Only if a recording is active, path is valid, and action is approved.
jcmd 18452 JFR.dump filename=/secure/evidence/tomcat-incident.jfr
~~~

Per JDK 21 documentation, `JFR.dump` writes data from a running recording to disk **without stopping it**. Do not confuse with `JFR.stop`. An existing JFR snapshot captures history leading up to the incident, whereas starting a new recording post-onset only captures **from that moment forward**.

JFR overhead is non-zero; if none is active, start one only with explicit settings, size/duration caps, CPU/memory review, and approval. Check `jcmd <pid> help JFR.dump` on your live JDK. JFR files can also contain class names, stack traces, thread data, and sensitive values—protect them as sensitive incident artifacts.

## 11. Live Tomcat metrics via JMX

Tomcat exposes useful MBeans while the JVM responds. ObjectNames and domains vary by Host/Connector/name, so **list MBeans on the live instance** instead of hardcoding one ObjectName and assuming it covers every Connector.

| MBean/JMX group | Example metrics | Operational question |
|---|---|---|
| `Catalina:type=ThreadPool,*` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `connectionCount` (Connector-dependent) | Are workers saturated? |
| `Catalina:type=GlobalRequestProcessor,*` | `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent` | Is the node still serving? Are error rates spiking? |
| `Catalina:type=Manager,*` | `activeSessions`, session expired/created | Did sessions spike or near timeouts? |
| JVM `Memory`/`GarbageCollector` | Heap/non-heap, collection count/time | Are GC pauses climbing? What is post-GC heap? |
| JDBC DataSource factory | Active/idle/waiters, borrow failures per pool | Is the DB pool exhausted or leaking connections? |
| Executor/Tomcat Connector | Queue, threads, active requests per implementation | Is the choke point in workers, queues, or downstream? |

MBean request counters usually **accumulate since process start**. Only the delta between two samples on the same JVM yields rates. Never read `errorCount=10000` as “10,000 errors in the last minute” without timestamps and counter deltas. Post-restart counter resets are normal; monitoring must track process identity.

### 11.1. Tomcat Manager status without a JMX client

If Manager is deployed and authorized, endpoints include:

~~~text
https://admin.internal.example.test/manager/status?JSON=true
https://admin.internal.example.test/manager/status/all?JSON=true
~~~

The `manager-status` role fits read-only inspection. It exposes JVM/Connector details, though not all app/JDBC metrics. **Never** expose Manager to the public Internet, never grant `manager-script`/`manager-jmx` when only status is needed, and never put passwords in URLs or shell history.

### 11.2. Spaced snapshots matter

Where safe, take one sample during the failure and another seconds later with matching node/JVM labels. Repeated `currentThreadsBusy=200/200` alongside falling throughput strengthens a blocked-pool hypothesis; falling busy count with rising RPS suggests a brief burst. Correlate with healthy baselines and proxy/DB data rather than diagnosing from one number.

## 12. Preserving logs before rotation or loss

Focus on the **time window** just before the alert, during the outage, and immediately after recovery. Sources:

| Source | Where to look | Data |
|---|---|---|
| Catalina/JULI | `$CATALINA_BASE/logs/catalina.*.log`, `localhost.*.log` | Startup, Context failures, stack traces |
| `AccessLogValve` | `*_access_log.*` or configured Valve path | URL paths, methods, statuses, latency, client IPs |
| Console/systemd | `journalctl -u <unit>` | Stderr/stdout, JVM errors, signals/thread dumps |
| JVM GC log | `-Xlog:gc*` output if enabled | GC pauses, allocation/heap history |
| JVM fatal/OOM artifacts | `hs_err_pid*.log`/heap dumps if generated | VM crashes, OOMEs, native failures |
| Reverse proxy/LB | Edge access/error logs and traces | 502/503/504, upstream nodes, timeouts/retries |
| Database/JDBC pool | DB logs, connection waits, query/lock timings | Downstream health |
| Orchestrator/OS | Pod events, cgroup OOMs, kernel/syslog | `OOMKilled`, evictions, restart reasons |

**Never copy only the “latest” file**: access/GC logs may have rotated during the incident hour. Record file paths, mtimes, timezones, retention, and storage locations. On ephemeral volumes, copy to durable storage before the pod/container is replaced.

### 12.1. Access logs isolate the failing layer

Correlate by request/correlation ID when available:

~~~text
Client -> LB -> Tomcat Connector -> Servlet -> DB
          |         |                 |
        504      200? timeout      query blocked?
~~~

If the LB logs `504` while Tomcat access logs record `200` tens of seconds later, the response arrived past the proxy timeout—completely different from Tomcat returning `500` early. If the LB logs `502` with zero matching Tomcat access log entries, inspect TCP/TLS/AJP/connect/HTTP parsing or logging scope before blaming Servlets.

### 12.2. Keep time units consistent

`AccessLogValve` `%D` logs **milliseconds on Tomcat 9** yet **microseconds on Tomcat 10.1/11**. On Tomcat 10.1/11, `%{ms}T` explicitly logs milliseconds. Never compare “duration=100000” from Tomcat 11 directly against “duration=100” from Tomcat 9 when both represent 100 ms.

Normalize proxy, Tomcat, JVM, and DB timestamps for timezone and clock skew. Use UTC in incident timelines while preserving original raw timestamps for auditability.

## 13. Containers and Kubernetes: evidence vanishes faster

An orchestrator can replace a Tomcat container before operators ever attach to the JVM. In Kubernetes, a replacement Pod gets a new UID; `kubectl logs --previous` reads only logs from the **prior container instance within that same queried Pod** if still present—not permanent history across deleted Pods.

Illustrative commands from an authorized `kubectl` workstation:

~~~bash
# Replace namespace/pod/container with actual values.
kubectl -n prod get pod catalog-abc123 -o wide
kubectl -n prod describe pod catalog-abc123

# Fetch current container logs with timestamps over a narrow window.
kubectl -n prod logs catalog-abc123 -c tomcat \
  --timestamps --since=30m

# If the container restarted INSIDE THE SAME POD and prior logs remain:
kubectl -n prod logs catalog-abc123 -c tomcat \
  --previous --timestamps

# Inspect restart reasons/last termination in Pod status.
kubectl -n prod get pod catalog-abc123 -o json
~~~

Commands are for learning; run only on authorized clusters and protect output since Pod metadata/logs can expose internal endpoints, secret references, or user data. `kubectl describe` reveals scheduling events, probe failures, `OOMKilled`, or evictions per permissions/retention. **Never equate exit code 137 blindly with `OOMKilled`** in every case; verify `lastState.terminated.reason`, cgroup/kernel records, and orchestration events.

### 13.1. Capture order while a Pod is still alive

1. Record Pod name **and UID**, container ID, image digest, node name, restart count, and start time.
2. Ship logs/metrics to central storage or an access-controlled durable location.
3. If JVM snapshots are needed, run `jcmd` **inside the exact process namespace** via an approved cluster debug mechanism, writing outputs to an extractable volume.
4. Only then perform drain/rolling replacement per runbook.

Never reflexively run `kubectl delete pod`, `rollout restart`, or scale-out simply to “fix it fast” without checking impact on sessions, readiness, and DB load. During a shared DB outage, restarting every Pod triggers connection storms and worsens the failure.

### 13.2. systemd and host-based Tomcat

On systemd VMs, prior process logs may remain in the journal depending on retention:

~~~bash
# Example only when the actual unit is named tomcat.
journalctl -u tomcat --since '2026-11-28 09:30:00 UTC' \
  --until '2026-11-28 10:30:00 UTC' --no-pager
~~~

Never paste full `journalctl` output or system properties onto public tickets. Verify whether `catalina.out` actually exists: Java running under systemd, Windows Services, or containers often does not use that file.

## 14. Quick runbook: low-impact Linux snapshot

This script only **reads/saves evidence** for an operator-verified PID. It **never restarts, kills, heap-dumps, or triggers full GC**. Adapt and test it in staging rather than treating it as a universal forensic suite:

~~~bash
#!/usr/bin/env bash
set -u
umask 077

# Lab usage: ./capture-tomcat.sh <verified-jvm-pid> <restricted-dir>
# Example: ./capture-tomcat.sh 18452 /var/tmp/tomcat-incidents
PID="${1:-}"
ROOT="${2:-}"

case "$PID" in
  ''|*[!0-9]*)
    echo "Requires verified integer PID of the Tomcat JVM" >&2
    exit 2 ;;
esac

if [ -z "$ROOT" ] || ! kill -0 "$PID" 2>/dev/null; then
  echo "Requires writable ROOT and a live/accessible PID" >&2
  exit 2
fi

UTC="$(date -u '+%Y%m%dT%H%M%SZ')"
OUT="${ROOT%/}/tomcat-${PID}-${UTC}"
mkdir -p -- "$OUT" || exit 1

date -u '+capture_utc=%Y-%m-%dT%H:%M:%SZ' > "$OUT/manifest.txt"
printf 'pid=%s\n' "$PID" >> "$OUT/manifest.txt"
hostname >> "$OUT/manifest.txt"

ps -p "$PID" \
  -o pid,ppid,user,lstart,etime,%cpu,%mem,rss,nlwp,stat,comm \
  > "$OUT/process.txt" 2>&1
uptime > "$OUT/uptime.txt" 2>&1
free -m > "$OUT/memory.txt" 2>&1
df -h > "$OUT/disk.txt" 2>&1
df -i > "$OUT/inodes.txt" 2>&1
ss -s > "$OUT/socket-summary.txt" 2>&1

if command -v jcmd >/dev/null 2>&1; then
  jcmd "$PID" VM.uptime > "$OUT/jvm-uptime.txt" 2>&1
  jcmd "$PID" GC.heap_info > "$OUT/heap-info.txt" 2>&1
  for n in 1 2; do
    date -u '+dump_utc=%Y-%m-%dT%H:%M:%SZ' \
      > "$OUT/thread-${n}.txt"
    jcmd "$PID" Thread.print -l >> "$OUT/thread-${n}.txt" 2>&1
    [ "$n" -eq 1 ] && sleep 5
  done
else
  echo 'jcmd unavailable' > "$OUT/jcmd-unavailable.txt"
fi

printf 'Evidence directory: %s\n' "$OUT"
~~~

In namespaced/containerized environments, adapt output paths accordingly. Partial failures can happen (missing tools, stopped process, attach permission denied); **never declare PASS just because the output directory exists**. Verify each file holds valid timestamped contents, and pair with manifests covering monitoring/proxy/DB snapshots.

### 14.1. What this script intentionally does **not** do

- Does not auto-match JVMs by vague name to avoid attaching to the wrong process.
- Does not read `/proc/PID/environ`, passwords, cookies, heap dumps, or all Java system properties.
- Does not run `GC.run`, `findleaks`, `kill -9`, `systemctl restart`, or `kubectl delete pod`.
- Does not copy all of `CATALINA_BASE` or configs containing secrets.
- Does not transmit artifacts to poorly secured external destinations.

Any deeper capture requires weighing blast radius and operational authorization.

## 15. Diagnosing 100% CPU before restarting

Suppose Tomcat A burns high CPU and p99 spikes:

1. Capture **process CPU** and **per-OS-thread CPU** via `top -H`; confirm DB/proxy/sibling processes are not the consumer.
2. Capture 2–3 closely spaced HotSpot thread dumps.
3. Map hot OS TIDs (decimal) from `top -H` to `nid=0x...` (hex) in the dumps; inspect those stacks.
4. Correlate requests/URLs/correlation IDs in the same window; separate app CPU from GC/JIT/native work.
5. If JFR is active, dump the recording for CPU samples, GC, and lock contention.
6. Check recent triggers: rollouts, data skew, request floods, infinite loops, huge JSON serialization, expensive log formatting.

**Different hypotheses:**

| Evidence | Hypothesis | Next check |
|---|---|---|
| One worker thread stays `RUNNABLE` in the same code | Busy loop/expensive algorithm | CPU profile, code path, input data |
| GC/VM threads heavily active, rising pauses | Memory pressure/GC thrashing | GC logs, post-GC heap, allocation rate |
| Many workers `BLOCKED` on one monitor | Lock contention | Lock owner, stack of thread holding the lock |
| High host CPU while Tomcat process CPU stays low | External cause outside Tomcat | Host processes, CPU throttling, noisy neighbors |

`RUNNABLE` alone does not prove 100% CPU burn; a thread may be inside native/socket operations. Pair OS CPU sampling with multiple thread dumps.

## 16. Diagnosing 502/503/504 and hung requests

When proxies report errors:

- **`502`**: typically backend connection resets, malformed responses, TLS/protocol mismatches, or upstream failures.
- **`503`**: typically no healthy backends or capacity exhausted, though apps can also return 503 intentionally.
- **`504`**: proxy timeout waiting on upstream; not yet proof Tomcat is “hung”.

Evidence order:

1. Proxy access/error logs: upstream name/IP, connect time, response time, retries, and 502/503/504 causes.
2. Tomcat access logs for matching request IDs/URLs, status, duration, and timestamps.
3. Tomcat JMX: `currentThreadsBusy/maxThreads`, active connections, `requestCount` deltas.
4. Thread dumps: workers waiting on DB, HTTP clients, locks, or active computation.
5. DB/service metrics: pool waiters, query locks, downstream timeouts, circuit breaker states.
6. OS sockets/FDs, file descriptors, and TCP backlogs when suspecting accept/connect drops.

If access logs lack matching requests, **do not** immediately conclude requests never reached the machine: rejections before the Servlet/Context, Valve scoping, or failed proxy connections can all omit logs. Correlate hop by hop.

### 16.1. Avoid “raise maxThreads and restart”

Tomcat enforces multiple independent limits: `maxThreads`, `maxConnections`, `acceptCount`, executors, async requests, and JDBC pools. When 200 workers stall waiting on a `DataSource` capped at `maxTotal=20`, raising `maxThreads` lengthens queues without fixing the DB bottleneck.

When `busyCount` hits ceiling, capture stacks and pool metrics **before** tweaking threads. Preserve current state until evidence arrives, unless emergency service recovery requires immediate intervention.

## 17. Diagnosing OOMs, crashes, and memory leaks

Separate these scenarios:

| Symptom | Evidence to preserve | Common mistake |
|---|---|---|
| `OutOfMemoryError: Java heap space` | GC logs, heap trends, HPROF if present/approved | Restarting without analyzing retained objects |
| `OutOfMemoryError: Metaspace` | Classloader stats, redeploy history, metaspace usage | Raising `-Xmx` alone |
| `unable to create native thread` | `nlwp`, native memory/limits, thread dumps, OS process limits | Raising heap when threads/native hit limits |
| Container `OOMKilled` | Pod `lastState`/events, memory cgroup, RSS, GC/heap trend | Automatically assuming a heap leak |
| HotSpot fatal error/crash | `hs_err_pid*.log`, core dump if policy allows, JVM/native versions | Deleting crash files while cleaning up |
| Prolonged GC pauses | `-Xlog:gc*`, post-GC heap, allocation rate | Running `GC.run` to “free RAM” |

Once a process is dead, **you cannot capture a thread dump of the old JVM** with `jcmd`. Focus on pre-crash artifacts, log collectors, kernel/cgroup events, and externally stored JFR/metrics. Reproduce in staging or enable GC logs, OOME dumps, and continuous JFR for next time—never pretend you captured pre-crash state when none exists.

### 17.1. Suspecting classloader leaks after redeploys

Repeated Tomcat reloads/redeploys can leave old classes, threads, timers, or JDBC drivers pinned if apps skip cleanup. Watch for Metaspace climbing across deploys, old thread names lingering, JMX resources left registered, or memory-leak warnings in logs. Never treat `Manager findleaks` as a lightweight check because it can trigger GC. Prefer tracking classloader counts/GC trends and capturing HPROF only when its impact is approved.

## 18. Protecting evidence and chain of custody

Even a “stack-only” thread dump can expose method names, URLs, file paths, SQL fragments, or indirect object details. Heap dumps and runtime configs are far more sensitive.

### 18.1. Mandatory controls

- **Location:** store outside web roots, outside `$CATALINA_BASE/webapps`, and off ephemeral volumes if needed past restarts.
- **Permissions:** restrict to authorized personnel; on Unix use `umask 077` and strict directory/file modes.
- **Encryption:** encrypt at rest and in transit per policy; never upload HPROF/logs straight to public tickets/chat.
- **Minimization:** collect only the relevant time window, preferring low-PII fields; avoid unneeded secrets.
- **Identification:** log UTC timestamp, hostname, PID/process start, Tomcat/JDK version, file source, and operator.
- **Integrity:** generate SHA-256 checksums to detect tampering across handoffs.
- **Retention:** define who may read, retention deadlines, and deletion workflows; incident files are not exempt from data-governance policy.

Example after gathering valid files in a secured directory:

~~~bash
# Run inside the verified evidence directory, not an arbitrary folder.
cd /secure/evidence/incident-123
sha256sum *.txt *.jfr > SHA256SUMS
~~~

This assumes both `*.txt` and `*.jfr` exist; if one glob matches nothing, the shell may report an error. In practice, pass real file lists and maintain a verifiable manifest. Never treat checksums as cryptographic origin signatures without formal chain-of-custody/audit controls.

### 18.2. Never dump credentials into diagnostic outputs

Avoid unredacted capture of:

- `jcmd VM.command_line` and `VM.system_properties` (can contain `-Dpassword=...`).
- `/proc/PID/environ`, Kubernetes secret material, raw HTTP `Authorization`/`Cookie`.
- Passing passwords as CLI arguments, leaking them in process listings/shell history.
- Copying heap dumps/JFR/traces into world-readable directories.

If a security incident is suspected, consult security teams before redacting or copying: sometimes you must **retain an ACL-locked original** alongside a redacted copy for collaboration, complete with checksums and logs.

## 19. Pre-restart decision checklist

| Step | Captured / If unavailable | Notes |
|---|---|---|
| 1. Incident UTC timestamp, impact scope, and decision owner | Recorded or noted “unavailable” | For auditability |
| 2. Node/Host/Pod UID, JVM PID, and start time | Verified accurately | Avoid attaching to wrong process |
| 3. Tomcat/JDK/WAR versions and recent changes | From inventory/releases | Without dumping raw secrets |
| 4. Proxy/LB statuses, error/latency trends, backend health | Snapshot saved | Never inspect post-restart state alone |
| 5. OS CPU/RSS/disk/FD/sockets/cgroup | Minimal snapshot | Separate host from JVM |
| 6. Tomcat Connector/JMX, DB pool, session metrics | Snapshot if reachable | Record MBean names/sample times |
| 7. One or more thread dumps | Captured, or attach unavailable | Protect sensitive data |
| 8. GC/heap trends, existing JFR | Captured if safe | Heap dump not mandatory |
| 9. Tomcat/access/GC/proxy/DB/kernel logs | Retrieved | Watch rotated/`--previous` logs |
| 10. Artifact paths, read ACLs, disk space, and checksums | Verified | Keep off volumes about to vanish |
| 11. Drain, session/failover, and rollback plan | Approved | Avoid mass simultaneous restarts |
| 12. Who monitors post-restart health and metrics | Clear owner | Never mark resolved merely because process is up |

**Skip heavy steps during emergency recovery**, yet record explicitly what was skipped and why. That transparency supports post-incident analysis instead of guessing from missing evidence.

## 20. Post-restart: verify and compare without closing tickets prematurely

Once an approved restart finishes, verify immediately:

1. New JVM PID/process start time or new Pod UID/container ID.
2. Tomcat Connectors bound ports cleanly; startup logs show zero critical errors.
3. Exact Context/WAR version loaded; JNDI/DB pools/SSL keystores ready.
4. Readiness, liveness, and smoke tests for key business flows.
5. Error rates/latency/RPS at the proxy and individual backends; sessions/login/failover.
6. New GC/RSS/native/heap vs. baseline, especially after warm-up and returning load.
7. Worker busyness, connection counts, DB pool waiters, retry counts, and external dependencies.
8. Root-cause remediation plan, incident report, and alerting/snapshot improvements.

When `requestCount`/`errorCount` counters reset on restart, **never compute deltas across two different JVM lifetimes**. For memory leaks, dropping RAM right after a restart is expected—never proof the leak is fixed. Monitor across at least one full load/release cycle and compare against pre-restart telemetry.

### 20.1. Short post-recovery report template

~~~text
Incident: INC-EXAMPLE-001
Service: catalog / Tomcat nodeA
Detected UTC: 2026-11-28T10:12:31Z
Pre-restart PID: 18452
Tomcat/JDK/WAR: 11.x / JDK 21 / catalog-build-42
Impact: p99 high, proxy 504 increasing
Before: 2 thread dumps, GC/JMX, proxy+Tomcat logs captured
Evidence directory: restricted incident storage; checksum verified
Hypothesis: Tomcat workers waiting for DB connections
Recovery action: node drained and restarted by approved operator
After: new PID, readiness passes, proxy errors drop
Not proved: root cause; pool/DB investigation still open
Follow-up: analyze stacks + DB lock/query/pool metrics, define fix
~~~

This template separates **symptoms/observations**, **hypotheses**, and **proven facts**. Never treat “errors disappeared after restart” as proof a specific class or subsystem had a bug.

## 21. Lab exercise

Practice in a lab/staging Tomcat without disrupting production:

1. Run a WAR exposing `/health/ready` and an endpoint simulating wait/blocking with a **finite timeout** (never an infinite loop).
2. Enable access logs, GC logs, and Tomcat/JMX metrics; prepare staging monitoring/proxy.
3. Record Tomcat/JDK versions, PID, start time, environment, and healthy baseline.
4. Generate modest load so a few workers wait on the simulated downstream; observe errors/latency and busy threads.
5. Capture `top -H`, two spaced `jcmd Thread.print -l` dumps, `GC.heap_info`, and pool metrics.
6. If testing virtual threads on JDK 21+, try `Thread.dump_to_file -format=json` and note differences from traditional dumps.
7. If JFR is enabled in the lab, run `JFR.check` and `JFR.dump`, skipping heavy heap dumps unless running a dedicated exercise.
8. Gather access and application logs, linking them via safe correlation IDs and normalizing timestamps to UTC.
9. Record checksums, permissions, and evidence paths; verify files sit outside webapp directories.
10. Perform a controlled restart **in the lab**, record the new PID, and compare JMX counters/threads/GC.
11. Write an incident report documenting which evidence vanished post-restart and which hypotheses remain unproven.
12. Delete lab artifacts per retention; never commit sensitive heap/thread/log files to repositories.

### Completion criteria

- At least two thread dumps with commentary on **presence/absence** of repeated stacks, not just line counts.
- A before–after timeline with UTC, PID/Pod identity, and release version.
- Signals from Tomcat/JVM plus at least one external layer (proxy or DB).
- Clear distinction between low-impact diagnostic commands and heap dumps/full GCs.
- Documented file-protection controls and explicit limits of captured evidence.
- Preliminary conclusion **grounded in observations**, avoiding unproven root-cause claims.

## 22. Pitfalls to avoid

- **“Restarting cleared errors, so it is fixed.”** False: restarting often only wipes transient broken state.
- **“Always take a heap dump before every restart.”** False: high pause, PII exposure, and disk exhaustion risks make it non-default.
- **“One `RUNNABLE` thread dump proves a CPU loop.”** False: correlate OS CPU and multiple samples.
- **“`WAITING` means deadlock.”** False: idle threads in executors/selectors wait normally.
- **“Rising RSS means a Java heap leak.”** False: check native/direct buffers, thread stacks, and cgroup usage.
- **“JDK 21 `Thread.print` always shows every virtual thread.”** False: consider `Thread.dump_to_file` for virtual threads.
- **“If attach fails, send `kill -9` to trigger a dump.”** False: `SIGKILL` terminates the process immediately without dumping threads.
- **“Manager `findleaks` is free.”** False: it can trigger a full GC.
- **“`kubectl logs --previous` always retrieves logs after Pod deletion.”** False: depends on container instance within the Pod and retention.
- **“`requestCount` continues smoothly after a restart.”** False: counters reset per JVM lifetime.
- **“Missing access log entries prove requests never reached Tomcat.”** Not necessarily: Valve scope, Connector/parsing, buffering, or rotation can explain gaps.
- **“Backing up Tomcat logs alone is enough.”** False: proxy/DB/OS/cgroup/JMX evidence covers causes outside Servlets.
- **“Once saved, dumps can be pasted into public tickets.”** False: dumps can hold credentials, PII, and confidential internals.

## 23. Concise production checklist

- [ ] Runbook defines tiered capture A/B/C and stop conditions to restore service quickly.
- [ ] UTC incident timestamp, node/PID/start time/Pod UID, and artifact release recorded.
- [ ] Pre-restart telemetry captured from proxy, Tomcat, JVM, DB, and OS/storage at the appropriate tier.
- [ ] At least one thread dump captured before JVM exit when attach is feasible and safe.
- [ ] Multiple dumps/per-thread OS CPU captured when deadlocks or CPU hotspots are suspected and time permits.
- [ ] `GC.run`, `GC.heap_dump`, and Manager `findleaks` excluded from default checklist.
- [ ] Active JFR recordings checked/dumped safely without stopping recordings unintentionally.
- [ ] Never assumed NMT was enabled; only use `VM.native_memory` when valid startup flags exist.
- [ ] Diagnostic files written to durable, spacious storage outside web roots and ephemeral volumes.
- [ ] Accounted for differences across Tomcat 9/10.1/11 and JDK diagnostic commands.
- [ ] Logs shared externally exclude raw cookies, tokens, and `Authorization` headers.
- [ ] Kubernetes `--previous` logs/Pod events or systemd journal archived where applicable.
- [ ] Evidence enforces checksums/manifests, strict permissions, encryption, and retention.
- [ ] Restarts follow drain/readiness/rollback procedures without mass-restarting fleets across shared DB outages.
- [ ] Post-restart verification checks exact WAR/Context, new JVM PID, health, sessions, and SLOs.
- [ ] Counter deltas are never computed across restarts, and lower latency alone never closes root-cause tracking.
- [ ] Incident report records hypotheses, evidence, missing items, and remediation owners.

## 24. Summary

- **Pre-restart evidence is far more valuable than screenshots taken after the JVM recovers**, because thread states, connections, locks, heap contents, and counters vanish once the process is replaced.
- Never sacrifice recovery speed for heavy diagnostics; follow **minimal snapshot first, deeper capture once a node is isolated**.
- Thread dumps, OS CPU/RSS/FDs, active GC/JFR data, Tomcat JMX, and proxy/DB logs usually suffice to form initial hypotheses.
- Heap dumps, histograms, and full GCs require explicit risk decisions covering impact, disk space, PII, and approvals.
- On Kubernetes, preserve PID/container/Pod identity, `--previous` logs, and `OOMKilled` evidence before old objects disappear.
- Guard evidence like sensitive production data: maintain UTC timelines, provenance, checksums, ACLs, encryption, and retention.
- Post-restart, track matching metrics on the **new JVM lifetime** and continue root-cause remediation rather than merely marking the system green.

## References

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App How-To: Status, Thread Dump, Find Leaks](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — The Valve Component: AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [JDK 21 — `jcmd` Command Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [JDK 21 — Diagnostic Tools and Troubleshooting](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [JDK 21 — Virtual Threads and Thread Dumps](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Kubernetes — `kubectl logs` Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)

A sound “capture evidence before restarting” workflow does not try to record everything. It enables operators to **preserve volatile clues, avoid worsening disruption, protect sensitive data, and gather solid footing to fix root causes**, rather than trapped in endless Tomcat restart loops whenever incidents return.
