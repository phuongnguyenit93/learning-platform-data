# Evaluating Backlogs, File Descriptor Limits, and Socket Counts

A Linux API keeps running, DNS returns the right IP, and some existing clients continue exchanging data. During peak hours, however, new clients hit `Connection refused`, time out during TCP connect, or wait excessively for HTTP responses. Operations runs `ss -s`, sees many TCP sockets, someone checks `ulimit -n` returning `1024`, and immediately proposes "raise `somaxconn`, raise `nofile`, and restart." Doing so might mask symptoms for a few minutes without fixing the underlying mechanism: **connection accept queues, file descriptor limits, and socket counts are distinct resources**, measured by different tools and counters.

This lesson belongs to the **Linux Diagnostics** chapter of the `NETWORK_TROUBLESHOOTING` module. We work from symptoms and blast radius through DNS → IP/routing → TCP → TLS → HTTP, using `ss`, `/proc`, `nstat`, application logs, and packet captures to isolate bottlenecks before altering configurations. The focus is on **reading Linux metrics accurately**, avoiding hasty conclusions from a lone `LISTEN` line or `Too many open files` message.

> **Scope and safety:** `api.lab.test`, `192.0.2.10`, `198.51.100.20`, `203.0.113.25`, and sample PIDs/logs are strictly illustrative. Observation commands are read-only when run as shown; some require elevated privileges per host policy. Never port-scan, flood connections, deliberately saturate backlogs, raise limits, or restart production services without approval. FD/PCAP/log outputs can expose sensitive paths and metadata; collect only the minimum authorized scope.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TCP SYN/request backlog** from a Linux listener's **accept queue**, and explain the actual roles of `listen(backlog)`, `net.core.somaxconn`, and `net.ipv4.tcp_max_syn_backlog`.
2. Correctly read **`Recv-Q`/`Send-Q` on `LISTEN` lines** of `ss -lnt` without confusing them with `ESTABLISHED` receive/send buffers.
3. Explain `RLIMIT_NOFILE` soft/hard limits, `EMFILE`, `ENFILE`, the global file table, and FDs held by sockets, files, pipes, and eventfds.
4. Count and classify **FDs of the exact target process**, sockets across TCP states, and spot patterns of `CLOSE_WAIT` leaks, `TIME_WAIT` buildup, or accept-queue saturation.
5. Correlate `ss`, `/proc/<pid>/limits`, `/proc/<pid>/fd`, `prlimit`, `systemctl show`, `nstat`, and packet captures with `accept4`/`socket` logs to form grounded hypotheses.
6. Separate FD exhaustion from **SYN backlog pressure, conntrack exhaustion, ephemeral-port exhaustion, memory/CPU pressure, firewall drops, proxy timeouts**, and container/namespace limits.
7. Write incident reports showing **before/after states, measurement windows, source–target scope**, regression checks, and rollback plans rather than blindly bumping limits.

## 2. Resource Map: Look at the Right Layer First

```text
Client -> DNS/A/AAAA -> route/firewall/NAT -> TCP SYN
                                             |
                                      Server kernel TCP
                               +-------------+--------------+
                               |                            |
                         SYN/half-open                Handshake succeeds
                         request state                      |
                               |                       Accept queue
                               |                      (established waiting
                               |                       for app accept())
                               |                            |
                               +--------------------> process accept()/accept4()
                                                            |
                                                   New accepted socket FD
                                                            |
                                                TLS / HTTP / application work
                                                            |
                                               close() or keep connection open
```

Core resource layers:

| Resource | Managed By | Indicators to Check | What It Does **Not** Equal |
|---|---|---|---|
| **SYN/request queue** | TCP stack before handshake completes | `SYN-RECV`, `tcp_max_syn_backlog`, SYN cookies/retry counters | Application FD count |
| **Accept queue** | Listening socket post-handshake, pre-`accept()` | `ss -lnt` `LISTEN` `Recv-Q`/`Send-Q`, `ListenOverflows`/`ListenDrops` | Total server TCP `ESTABLISHED` connections |
| **File descriptors** | Per-process FD table; system-wide kernel file objects | `/proc/PID/fd`, `/proc/PID/limits`, `EMFILE`/`ENFILE` | `TIME_WAIT` socket count equals FD count |
| **Active sockets/connections** | Kernel TCP + application | `ss -tan` states, process ownership | One `ss -s` line equals active user count |
| **Ephemeral ports/NAT state** | TCP source-port selection, NAT/conntrack | `EADDRNOTAVAIL`, port range, conntrack count | `RLIMIT_NOFILE` or listen backlog |
| **CPU/memory/app queues** | Scheduler, process/event loop, cgroups | CPU, memory, event-loop lag, logs | Simply raising backlog fixes everything |

**Principle:** A failure before TCP SYN-ACK and a failure after TCP/TLS returning HTTP 503 **cannot be lumped together as "socket overload."** First establish whether clients stall at DNS, TCP connect, TLS, or HTTP; then choose which queue, FD limit, or socket counter to measure.

## 3. What Is `listen(backlog)`—and What Is It Not?

### 3.1. Normal Lifecycle of a TCP Listener

An application calls `socket()`, `bind()`, and `listen(backlog)` to start accepting connections, then calls `accept()` or `accept4()`. Linux manages incomplete handshakes separately from completed connections **awaiting `accept()`**.

```text
Client                         Linux Kernel TCP                    App Process
  |                                  |                                  |
  | SYN ---------------------------->|                                  |
  |<------------------------- SYN-ACK |                                  |
  | ACK ---------------------------->|                                  |
  |                                  | places accepted-ready into queue |
  |                                  | (if room remains & valid)        |
  |                                  |                                  |
  |                                  |<----------- accept4() ------------|
  |                                  |------ connected socket FD ------->|
  |                                  |                                  |
  |<------------------------ TLS/HTTP from app once handled ------------|
```

Since Linux 2.2, the `backlog` argument of `listen()` caps **the queue of completed connections awaiting `accept()`** per Linux semantics; incomplete handshakes are bounded by separate mechanisms including `tcp_max_syn_backlog`. Never apply an outdated "backlog = max SYNs" definition to modern Linux.

### 3.2. `somaxconn` Is a Ceiling, Not Current Connection Count

An app may call `listen(fd, 8192)`, yet the Linux kernel enforces a ceiling via `net.core.somaxconn`; larger requests are clamped per kernel implementation. Always check:

- What `backlog` did the app/framework actually pass to `listen()`? Raising `somaxconn` **does not force** the app to use more if the app passed a smaller number.
- Which kernel/namespace holds the listener? Network sysctls can be scoped per network namespace depending on parameter and kernel version.
- What **effective queue limit** does `ss -lnt` report in the exact host/namespace rather than guessing from sysctls?
- When multiple workers share `SO_REUSEPORT`, there can be **multiple listener sockets and accept queues** on the same IP:port; inspect each socket rather than merging them.

`somaxconn` does not cap total concurrent clients a server can hold **after `accept()`**. A service with backlog 256 can cleanly serve tens of thousands of already-accepted `ESTABLISHED` connections as long as app FDs, memory, and infrastructure keep up.

### 3.3. A Service Can Bottleneck After `accept()`

If the event loop calls `accept()` rapidly while workers handle TLS/HTTP slowly, the accept queue stays near 0 while **active socket FDs, application task queues, and memory** climb sharply. Thus `Recv-Q=0` on `LISTEN` does not prove healthy app latency; it reflects only the listener's accept queue snapshot.

Conversely, a full accept queue can mean the app **isn't calling `accept()` fast enough** due to CPU, thread pools, GC pauses, scheduling, or FD limits; raising backlog without fixing consumption only delays overflow slightly.

## 4. Two TCP Queues: SYN Backlog and Accept Queue

### 4.1. Separating by Handshake Phase

| Phase | What Client Sends | Server State | Related Limits/Parameters |
|---|---|---|---|
| SYN arrives at listener | SYN, awaits SYN-ACK | Request state like `SYN-RECV`/`request_sock`, unless SYN cookies/exceptions | `tcp_max_syn_backlog`, SYN cookies, policy |
| SYN-ACK sent, awaiting valid ACK | Client may send ACK | Not yet an accepted socket FD in process | SYN-ACK retransmits, request queue |
| Valid ACK completes handshake | ACK | Kernel moves connected socket into **accept queue** | `listen(backlog)`, `somaxconn`, app accept rate |
| App calls `accept4()` successfully | No extra packet needed | Connected socket handed to process as a **new FD** | `RLIMIT_NOFILE`, process CPU/memory |
| App reads/writes/closes | TLS/HTTP data | `ESTABLISHED`/closing socket, FD lifetime | Read/write paths, keep-alive, close handling |

**SYN cookies:** Under SYN queue pressure when enabled, Linux can encode partial handshake state into the SYN-ACK sequence number instead of keeping full request entries. Consequently, **`SYN_RECV` counts no longer reflect all incoming SYNs**; track `SyncookiesSent`/`Recv` alongside rates and counters. SYN cookies are a protection/fallback mechanism and do not solve accept-queue saturation or FD exhaustion.

### 4.2. Client Behavior Can Mislead When the Accept Queue Overflows

A common Linux behavior when the accept queue overflows: the server receives the final ACK, cannot enqueue the connected socket, and—depending on flags/kernel logic—may **drop/ignore that ACK** and retransmit SYN-ACK. The client may already think `connect()` succeeded or hang in TLS/HTTP while the server app has not accepted it. If `tcp_abort_on_overflow` is active, behavior shifts (e.g., actively sending RST in some situations).

**Never assume a single fixed pattern across all kernels, offloads, proxies, and Linux versions.** `tcp_abort_on_overflow` is not a "toggle on to cure backlog"—it changes failure modes and can break clients; inspect its setting and consult the owner before changing anything.

### 4.3. One Successful Connection Does Not Rule Out Accept Overload

If an app calls `accept()` erratically—sometimes fast, sometimes stalled—new clients may intermittently succeed while others time out. Load balancers or client retries further mask saturation as "random." Take **repeated samples during peak windows**, correlating `Recv-Q` with `ListenOverflows` deltas rather than running a single `curl /health` after traffic subsides.

## 5. Reading `ss -lnt`: `Recv-Q` and `Send-Q` for `LISTEN`

### 5.1. Minimal Read-Only Commands

```bash
# Inspect LISTEN sockets in the exact network namespace
ss -lnt

# Include process/FD details when authorized (may require sudo)
sudo ss -lntp

# Filter by local port, e.g., TCP/443
sudo ss -lntp 'sport = :443'
```

**Simulated** example output:

```text
State   Recv-Q  Send-Q  Local Address:Port  Peer Address:Port Process
LISTEN      23     128  0.0.0.0:443         0.0.0.0:*         users:(("api",pid=2101,fd=7))
LISTEN       0     512  [::]:8443           [::]:*            users:(("proxy",pid=3400,fd=11))
```

On standard Linux/`ss`, for **TCP `LISTEN`**:
- **`Recv-Q`:** count of completed connections currently **waiting for application `accept()`** at sample time.
- **`Send-Q`:** effective backlog limit reported for the **accept queue**.

Thus `Recv-Q 23 / Send-Q 128` **does not** mean "23 bytes received / 128 bytes sent." `LISTEN` `Recv-Q` differs completely from `ESTABLISHED` `Recv-Q` (unread bytes); `LISTEN` `Send-Q` is not "maximum bandwidth."

### 5.2. A Clean Snapshot Can Hide Burst Overflows

When an app calls `accept()` quickly, the queue can spike from 0 to 128 and drain back to 0 **between two 5-second samples**. `Recv-Q=0` does not prove the queue stayed empty throughout. Correlate snapshots with **`TcpExtListenOverflows`/`ListenDrops` deltas** and app accept metrics over matching timestamps. Keep sampling bounded and authorized; never run tight infinite loops on loaded production servers.

### 5.3. `Recv-Q == Send-Q` Is Not Yet the Root Cause

A listener at its limit signals queue pressure, yet you still must verify:

1. Does this queue belong to the **exact PID/port/namespace** serving failing requests?
2. Did `ListenOverflows` rise during the exact fault window?
3. Did the app stop calling `accept()` due to CPU, GC, thread pool, or `EMFILE`?
4. Are SYNs/ACKs reaching this backend, or did an LB/firewall drop them earlier?
5. With `SO_REUSEPORT`, is one listener socket overloaded while sibling sockets sit idle?

If permissions prevent reading the PID, record that limitation rather than guessing from another process on a similar port.

## 6. SYN Backlog, SYN Cookies, and Pre-`accept()` Limits

### 6.1. `SYN-RECV` Is Not Accepted Connections

While a server has sent SYN-ACK and awaits handshake completion under normal state tracking, `ss -nt state syn-recv` lists sockets/requests in `SYN-RECV`:

```bash
# Read-only observation; opens no new connections
ss -nt state syn-recv

# Filter local TCP/443 in the current network namespace
ss -Hnt state syn-recv 'sport = :443'

# Inspect related limits/settings
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n net.ipv4.tcp_syncookies
sysctl -n net.core.somaxconn
```

Elevated `SYN-RECV` counts can stem from **legitimate bursts, high RTT, SYN floods, packet loss, or blocked SYN-ACK/ACK return paths**. Never declare a DDoS from socket count alone. Conversely, **SYN cookies** reduce tracked request states below actual SYN volume, so `SYN-RECV` count is not a complete measure of SYN pressure.

### 6.2. Analyzing SYN Cookies Properly

`net.ipv4.tcp_syncookies` governs a kernel mechanism that can issue SYN cookies under certain conditions to avoid full request-state allocation on incoming SYNs. Typically, cookies engage when the SYN request queue faces pressure; exact triggers depend on kernel, config, and TCP options. Rising `SyncookiesSent` signals protection triggered—it **does not automatically prove an attack** or explain why clients fail.

Never disable SYN cookies or edit `tcp_max_syn_backlog` to "test" without baselines, packet checks, and security approval. Raising the SYN request backlog will not cure **accept-queue saturation** or **`EMFILE`**. Conversely, raising `somaxconn` does not resolve a SYN flood.

### 6.3. `net.core.netdev_max_backlog` Is a Different Queue

Despite having `backlog` in its name, `net.core.netdev_max_backlog` caps **the per-CPU input packet queue in the lower networking stack** on certain receive paths—not `listen(backlog)` or connections waiting for `accept()`. A host overloaded on softirq/packet processing may drop packets in `softnet`/NIC before TCP ever sees them, which should never be blamed on the accept queue.

Match each sysctl strictly to the **stage** where drops occur and timestamped evidence. Never change `netdev_max_backlog` because `ss -lnt` shows a full accept queue.

## 7. Linux Listener Counters: Read Deltas, Not Lifetime Totals

### 7.1. Inspecting `ListenOverflows` and `ListenDrops`

On Linux, `TcpExtListenOverflows` and `TcpExtListenDrops` are key indicators for listener pressure. The kernel can increment both on closely related code paths; **never assume they are two disjoint connection failures to sum together**, or that every increment maps 1:1 to one client request.

```bash
# iproute2 nstat exposes extended TCP counters
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|SyncookiesSent|SyncookiesRecv|SyncookiesFailed)'

# Read raw /proc format when verifying exact field names
cat /proc/net/netstat

# Inspect a failing listener (exact namespace/host)
ss -lntp 'sport = :443'
```

**How to measure:** capture snapshots **before** and **after** the fault window and compute deltas on the same host/network namespace. Depending on version, `nstat` may maintain internal history/deltas and flags; document the version/method rather than mixing reset baselines. `/proc/net/netstat` is a stack-wide source requiring **header line + matching value line** alignment; never parse blindly by column position. Counters are scoped per host/network namespace and cannot isolate one PID/port if multiple listeners share the namespace.

### 7.2. Multi-Source Inference Table

| Same-Window Indicators | Leading Hypothesis | Not Yet Proven |
|---|---|---|
| `LISTEN` `Recv-Q` hits `Send-Q`; `ListenOverflows` delta rises; `accept()` lags | Accept queue saturation | Whether slow accept is due to FD, CPU, or code |
| `SYN-RECV` rises; `SyncookiesSent` rises; accept queue stays low | SYN request pressure / handshake issue | Attack vs. legitimate traffic burst |
| `ListenDrops` rises alongside qdisc/CPU saturation | Listener/network stack processing drops | Exact drop point without logs/captures |
| Process FDs hit soft limit; logs show `accept4: EMFILE` | Per-process FD exhaustion | Whether TCP sockets or file/pipe leaks caused it |
| TCP connects cleanly, TLS/HTTP times out, accept queue empty | Post-accept or backend/proxy bottleneck | Kernel backlog definitely uninvolved |

Never conclude "zero overflows" from one sample between bursts: you may have missed the interval or queried the wrong counter scope. Align **timestamps, target IP/port, source, and capture points** across all checks.

## 8. File Descriptors (FDs): Sockets Are Only One FD Type

### 8.1. FDs Belong to a Process, Not a Service Port

Whenever a Linux process opens a file, socket, pipe, `eventfd`, `epoll` FD, or similar object, the kernel allocates an **FD slot in that process's FD table**. A TCP listener holds an FD; each connection returned by `accept()` normally consumes a connected socket FD in that process (or shared/passed among workers). All of these compete under **`RLIMIT_NOFILE`** alongside log files, Unix sockets, pipes, and other handles.

```text
API Process (PID 2101)
  FD 0,1,2       stdin/stdout/stderr (service-dependent)
  FD 7           TCP/443 LISTEN socket
  FD 8           epoll object
  FD 9           log file
  FD 10          UNIX socket to DB proxy
  FD 11..N       accepted sockets and other open files
```

Never count `ss -s` and declare a process uses that exact number of FDs: `ss` shows **kernel sockets/TCP states**, whereas `/proc/PID/fd` shows **one process's FD table**. Multiple FDs can point to one open file description, workers can inherit/share listener FDs, and the kernel retains TCP `TIME_WAIT` entries after the process has already closed its FD.

### 8.2. Soft Limit and Hard Limit

`RLIMIT_NOFILE` consists of:
- **Soft limit:** current limit enforced on the process for open FDs (`0` through `soft−1` in standard terms); exceeding it triggers `EMFILE`.
- **Hard limit:** ceiling above which an unprivileged process cannot raise its soft limit; raising the hard limit requires privileges/capabilities and obeys `fs.nr_open`.
- Child processes normally **inherit** limits across `fork`/`exec` unless init/service managers/apps override them; your interactive shell's limits do not represent an already-running daemon.

```bash
# Values for your CURRENT shell: not representative of the API service
ulimit -Sn
ulimit -Hn

# Actual limits of the service PID in /proc
cat /proc/2101/limits

# With prlimit and matching permissions: read nofile for that exact PID
prlimit --pid 2101 --nofile
```

`ulimit -n` returning `1024` in an SSH shell **does not** prove a systemd-managed API has a 1024 limit. `sudo`, systemd units, container runtimes, PAM logins, wrapper scripts, and runtime code can all set distinct limits. Inspect **the live process**; PIDs change on restarts, so always record timestamps and process identity.

### 8.3. `EMFILE` vs. `ENFILE` and `ENOBUFS`

| Syscall/Log Error | Common Interpretation | Verification Needed |
|---|---|---|
| `EMFILE — Too many open files` | Process hit **its own** FD limit | `/proc/PID/limits`, `/proc/PID/fd`, `open/socket/accept` logs |
| `ENFILE — Too many open files in system` | Kernel/system-wide file table limit may be hit | `fs.file-max`, `/proc/sys/fs/file-nr`, host-wide pressure |
| `ENOBUFS` | Insufficient networking buffers/resources on call path | Socket memory, skb/driver, cgroup/memory, kernel logs |
| `ENOMEM` | Insufficient memory for allocation | Host/container memory, kernel allocations, OOM/logs |
| `EADDRNOTAVAIL` | Cannot assign source address/ephemeral port for outbound connect | `ip_local_port_range`, 4-tuple, source bind/NAT |
| `EADDRINUSE` | Address/port already bound or collision | Existing binds/listeners, reuse options/port allocation |
| `ECONNREFUSED` / `ETIMEDOUT` | Client TCP rejected or timed out; multiple causes | SYN/SYN-ACK/RST, routes, firewalls, listener/accept |

**Important:** "Too many open files" in app logs can trigger when **opening a log file**, not only on `accept4()`; it can even silence logging and hide the primary fault. Capture syscall traces or stack logs where authorized.

## 9. Counting FDs of the Exact PID Without Altering the System

### 9.1. Read-Only Commands

```bash
PID=2101

# Count FD entries for this process; point-in-time snapshot
ls -U /proc/"$PID"/fd | wc -l

# Inspect soft/hard FD limits
cat /proc/"$PID"/limits

# Filter open sockets/files (may require sudo and reveal sensitive paths)
sudo lsof -nP -p "$PID"

# Inspect process and related PIDs; watch for multi-worker services
ps -p "$PID" -o pid,ppid,comm,etime,%cpu,%mem
```

`/proc/PID/fd` reflects **one process's FD table at the instant read**. FDs open and close continuously, so consecutive counts may vary. Permission denials on `/proc/PID/fd` or `lsof` omitting PIDs due to `ptrace`/`hidepid`/namespaces **do not mean zero FDs**. If a process restarts between samples, never switch PIDs and treat them as one continuous series.

**Note on `lsof`:** Output includes non-numbered entries like `cwd`, `rtd`, and `mem`, so never pipe raw `lsof` lines into `wc -l` and compare against `RLIMIT_NOFILE`. `lsof` paths/filenames may expose sensitive details; share only what is necessary.

### 9.2. FD Utilization Ratios and Growth Trends

If a process has a soft limit of 1024 and holds 960 FDs, snapshot usage is `960/1024 ≈ 93.8%`. However, **64 remaining FDs** does not guarantee 64 more clients: the app opens files, pipes, timerfd/epoll handles, DB connections, and workers, and each client may consume multiple FDs depending on architecture.

More importantly, FDs climbing steadily 300 → 600 → 900 over 5 minutes **while active traffic declines** strongly hints at a leak; conversely, rising FDs during rising traffic may reflect intended keep-alive/connection pools. Distinguish by classifying FD/socket states, lifetimes, app metrics, request rates, and close/error logs.

### 9.3. Multi-Process / Multi-Worker Services and Inherited FDs

A master process may hold 20 FDs while 8 worker processes each hold thousands of accepted sockets; checking only the master misses the true bottleneck. Conversely, one listening FD can be inherited across multiple workers, causing naive summing across `/proc/*/fd` to **double-count the same underlying resource**. Record PIDs, roles, worker/thread models, `SO_REUSEPORT`, and namespaces rather than checking an arbitrary `pidof` PID.

## 10. FD Limits Across systemd, Containers, and Network Namespaces

### 10.1. Shell `ulimit` Is Not the Service's Limit

Under systemd, the service manager sets `LimitNOFILE=` when launching the unit. Processes may also adjust their own limits within hard bounds or spawn via wrappers. Read-only inspection (do not modify):

```bash
# For an example systemd unit you are authorized to inspect
systemctl show api.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft

# Compare with ACTUAL limits on the running PID
cat /proc/2101/limits

# Never run "systemctl restart" during active diagnosis
```

If a unit spawns multiple workers, `MainPID` may not be the process hitting the limit. If **socket activation** via a `.socket` unit is used, systemd may open the listener/backlog before handing FDs to the service; verify **who owns the listening socket** and unit config rather than reading only the `.service` file. Docker/Kubernetes/other runtimes apply `RLIMIT_NOFILE` independently of host systemd.

A `LimitNOFILE` value shown in config **never overrides** `/proc/PID/limits` of the live failing process: runtime adjustments or inheritance may differ.

### 10.2. Containers: Hostnames, PIDs, and Network Namespaces Differ

```text
Client -> Host/VIP 192.0.2.10:443
               |
        Host proxy/NAT/service
               |
      Container namespace A
        app 0.0.0.0:8080
        Container PID = 1
        Host PID = 2101 (example)
```

Host `ss -lnt` may show only the `:443` proxy listener while backend `:8080` lives inside the container's netns; `ss` inside the container sees only its netns. Container `/proc/1/limits` is the **app**, whereas host `/proc/1/limits` is init/systemd. Map namespaces and PIDs via authorized container tools before reading live processes.

In Kubernetes/service meshes, ingress proxies and sidecars maintain **their own FDs and connection pools**. A proxy can hit `EMFILE` while the backend has ample FDs, or the backend accept queue can saturate while the public LB looks fine. Split measurements across **`client→proxy`, `proxy→backend`, and `backend→dependency`** rather than declaring "API isn't listening" from an external timeout.

### 10.3. Cgroup Limits Are Not `RLIMIT_NOFILE`

`pids.max` caps tasks/processes/threads in a cgroup, and `memory.max` caps memory in cgroup v2; neither **replaces** `RLIMIT_NOFILE`. Memory or thread exhaustion can prevent spawning workers or slow down `accept()`, yet symptoms and logs differ from `EMFILE`. Never raise FD limits to cure CPU starvation or cgroup `pids` caps. Verify runtime, cgroup version, and target process before reading cgroup files.

## 11. Host-Wide File Table Limits and `file-nr`

### 11.1. `fs.file-max` and `fs.nr_open`

`fs.file-max` limits kernel-wide allocated file handles/open file objects per Linux accounting; `fs.nr_open` caps the maximum **`RLIMIT_NOFILE` a single process can request**. They serve different roles, and memory/other kernel limits may bite before either ceiling is reached.

```bash
# Read-only; missing permissions return matching errors
sysctl -n fs.file-max
sysctl -n fs.nr_open
cat /proc/sys/fs/file-nr

# When suspecting a process hit its cap, read limits on THAT EXACT PID
cat /proc/2101/limits
```

`/proc/sys/fs/file-nr` traditionally shows three numbers: **allocated file handles**, **allocated-but-unused file handles**, and **maximum file handles**. On many modern kernels, the second column stays `0`; never read those three numbers as "open / closed / TCP sockets" or sum them for a single service.

### 11.2. Never Sum `/proc/PID/fd` Across All Processes to Match `file-nr`

FDs and kernel file objects do not map 1:1: `fork`/`dup`/`sendmsg` share underlying file objects across multiple FDs/processes, and certain kernel resources/sockets account differently. Confirming `ENFILE` requires **syscall errors**, global counter trends, kernel logs, cgroup/memory checks, and multi-process impact. High `file-nr` alone does not prove global exhaustion, just as `EMFILE` is strictly per-process even when the host has plenty of global headroom.

### 11.3. Separating Single-Process Exhaustion from Host-Wide Exhaustion

| Observation | Stronger Suspect | Follow-Up Check |
|---|---|---|
| Only API PID 2101 logs `EMFILE`; other processes open FDs fine | API FD limit or leak | `/proc/2101/fd`, limits, socket states, app logs |
| Multiple unrelated processes hit `ENFILE` simultaneously | Host-wide file table / kernel resource cap | `file-nr`, `fs.file-max`, kernel logs |
| Service has low FDs yet slow `accept()`, high `Recv-Q` | App scheduling/workers/CPU | CPU, thread pools, GC, accept rate |
| High FDs yet syscall error is `ENOMEM` | Memory or cgroup pressure | OOM/memory metrics and failure path |
| Many `TIME_WAIT`, yet process FD count stays low | TCP close/reuse/kernel state | Outbound 4-tuples, ephemeral port range, NAT |

Speculatively bumping `fs.file-max` does not fix a process hitting its own `RLIMIT_NOFILE`. Raising `RLIMIT_NOFILE` only buys time before a leak consumes memory/socket tables. Determine **why FDs are growing** and verify safe capacity headroom first.

## 12. Counting Sockets and Reading TCP States on Linux

### 12.1. `ss -s` Is a Summary, Not Process FDs or Concurrent Users

```bash
# Socket state summary in inspected namespace
ss -s

# All TCP sockets, including LISTEN
ss -tan

# Filter by state and local port (if supported by installed ss)
ss -Htan state established 'sport = :443'
ss -Htan state close-wait 'sport = :443'
ss -Htan state time-wait

# Example counting local :443 ESTABLISHED rows at measurement time
ss -Htan state established 'sport = :443' | wc -l
```

**Limitations:** `ss` is a snapshot while sockets churn continuously; `wc -l` counts **displayed lines**, not unique users, HTTP requests, TLS sessions, container workloads, or FDs. `ss -s` totals vary by kernel/ss version; diagnosing a specific service requires filtering by **port, PID, namespace, local IP, and remote IP**. Frontend terminated TCP connections are separate from `proxy→backend` sockets.

### 12.2. TCP States to Distinguish

| TCP State | Brief Meaning | Resource Implications |
|---|---|---|
| `LISTEN` | Passively awaiting new connections | Listener FD, accept queue/request state |
| `SYN-SENT` | Active outbound connect awaiting SYN-ACK | Outbound socket FD usually open; route/firewall/port issues |
| `SYN-RECV` | Server-side handshake incomplete per standard tracking | Kernel request state, not yet an accepted app FD |
| `ESTABLISHED` | Handshake complete, TCP stream active | Usually holds an app socket FD if accepted (with proxy/kernel caveats) |
| `CLOSE-WAIT` | Local stack received peer FIN, awaiting app `close()` | Persisting alongside FD ownership suggests app not closing |
| `FIN-WAIT-1/2` | Local initiated close, awaiting FIN/ACK steps | Inspect close lifecycle and socket lifetimes |
| `LAST-ACK` | Local sent FIN after peer closed, awaiting final ACK | Reflects shutdown/ACK return path |
| `TIME-WAIT` | Kernel holds post-active-close safeguard state | Mainly kernel timewait objects/port reuse; **not one app FD per entry** |
| `CLOSING` | Simultaneous close in certain transitions | Check FIN/ACK and app close logs |

**`CLOSE_WAIT` vs. `TIME_WAIT`:** Thousands of `CLOSE_WAIT` sockets pinned to one PID and climbing steadily signal the app **never closes sockets after peer FIN**, leaking FDs; thousands of `TIME_WAIT` sockets often appear on clients opening short-lived outbound connections, yet do not mean the process still holds an FD for each entry.

### 12.3. Measure Trends Over Time Rather Than One Peak

A service holding 20,000 `ESTABLISHED` connections may be completely normal for long-lived WebSockets/keep-alive if FD and memory headroom suffice. A service holding 300 `CLOSE_WAIT` sockets is critical if the count **never drops across load cycles** and hits `EMFILE`. Track growth/decay rates, connection age distribution, request volume, and load rather than enforcing one universal socket threshold.

## 13. Ephemeral Port Exhaustion Is Not FD Exhaustion

### 13.1. Outbound Clients and Local Port Limits

When a process calls `connect()`, the kernel typically picks a **local ephemeral port** for the chosen source IP from the configured range and tuple rules. If no unused port/tuple is available or fixed binding conflicts, `connect()` can fail with `EADDRNOTAVAIL` or port allocation errors **even while FDs remain free**.

```bash
# Read-only IPv4/IPv6 ephemeral port range
sysctl -n net.ipv4.ip_local_port_range

# Inspect outbound and TIME_WAIT connections in namespace
ss -tan state time-wait
ss -tan state established

# Check actual source IP/route to peer
ip route get 198.51.100.20
```

`ip_local_port_range` is one constraint, not "max TCP sockets on Linux": ports can be reused across distinct **source/destination IP and destination port tuples**, subject to socket options, `TIME_WAIT`, and NAT state. Never multiply port range width by a constant as a rigid global connection cap. Saturation can also happen at an **external NAT gateway's port pool** while host ephemeral ports remain available.

### 13.2. Comparing `EMFILE` vs. `EADDRNOTAVAIL` on the Same App

An API holding 500 FDs while churning thousands of short-lived outbound connections to one fixed `peer IP:port` can hit **ephemeral port/tuple exhaustion**. An API holding 4,000 long-lived accepted client sockets can hit **its FD soft limit**. Each requires a different fix:
- FD: inspect close handling, connection pools, `RLIMIT_NOFILE`, and memory.
- Ephemeral ports/tuples: inspect outbound pooling/keep-alive, source IPs, `TIME_WAIT`, NAT, and backend fan-out.
Never enable `tcp_tw_reuse` or tweak kernel port ranges in production without measuring and obtaining owner approval.

## 14. Conntrack, Socket Memory, CPU, and Limits Outside `nofile`

### 14.1. Upstream Conntrack Table Can Saturate While Server FDs Are Empty

A firewall/NAT ahead of the API often uses connection tracking. If its table fills, incoming SYNs drop before reaching the server; server `ss -lnt` stays healthy and `/proc/PID/fd` shows ample headroom. Check gateway logs and counters rather than raising server backlogs to fix an upstream box.

```bash
# If netfilter conntrack is active and readable
sysctl -n net.netfilter.nf_conntrack_count
sysctl -n net.netfilter.nf_conntrack_max
```

On some kernels/namespaces, these sysctls **do not exist or are restricted**, which does not prove conntrack is empty. Devices may use other state engines or offloads. `count` hugging `max` flags capacity pressure; analyze **drop/insert/eviction deltas**, tuples, and live traffic.

### 14.2. Socket Memory and Cgroups

A process with free FDs can still exhaust socket buffer memory or hit cgroup memory limits/OOM. `ss -m`/`ss -tinm` exposes socket memory accounting where supported; kernel/system logs may record `ENOBUFS`/`ENOMEM` or memory pressure. Every accepted TCP socket consumes not only an FD, but also kernel socket structs, send/recv buffers, app/TLS buffers, and potentially thread/worker resources.

Never raise FD limits 100x without verifying memory budgets can sustain that connection count. Capacity planning must align **FDs, socket memory, CPU, RTT, load balancers, timeouts, and application behavior**.

### 14.3. The Failing Leg May Not Be the Listener You Checked

In `client → L4 LB → TLS proxy → backend`, the frontend may accept TCP cleanly while timing out opening **`proxy→backend`** due to proxy ephemeral ports, FDs, or worker limits. Seeing `Recv-Q=0` on the backend's `LISTEN` socket does not clear upstream issues. Trace each hop with its own tuple, logs, and process stats.

## 15. Runbook: From "New Connections Fail" to the Exact Layer Limit

### 15.1. Step 1 — Define the Incident and Control Reference

Record timestamp with timezone, source IP/VLAN/VPN, FQDN, DNS A/AAAA, destination IP:port, TCP/UDP, intermediate LB/proxy hops, blast radius, verbatim first error, and request IDs if app-level. Separate **new connections** from **existing keep-alive connections**.

| Client Observation | Proven Layer | Direction to Check |
|---|---|---|
| DNS `NXDOMAIN`/timeout | Pre-IP connection | DNS resolver, views, route to DNS |
| SYN retransmits, no SYN-ACK | TCP connect stalled | Path, firewall, SYN backlog/queue, host ingress |
| Immediate TCP RST | Active rejection | Listener bind, firewall `REJECT`, LB, overflow mode |
| TCP connects, TLS stalls | Reached TCP endpoint, pre-HTTP | Accept path, TLS workers/queues, PMTU, backend |
| TLS OK, HTTP 503 | Reached HTTP responder | Proxy, thread pools, dependencies, app overload |
| Existing connections fine, new ones time out | Fits listener/accept/conntrack pressure | Accept queue, rates/counters, LB retries |
| `accept4() = -1 EMFILE` | Process hit FD limit accepting | `/proc/PID/fd`, limits, FD leak/lifecycle |
| `connect() = -1 EADDRNOTAVAIL` | Outbound allocation / source port issue | Port range, tuples, NAT, source addresses |

Treat this as a priority guide, not rigid truth: an LB can return 503 because a backend hit `EMFILE`, a firewall can inject RST despite an open listener, or a client can see "connect succeeded" before the backend app calls `accept()` in certain overflow cases.

### 15.2. Step 2 — Diagram the Exact Failing Flow's Topology

```text
Client C -- edge firewall/NAT -- VIP L4 LB -- TCP/TLS Proxy -- API App -- DB/Cache
  |               |                |              |             |          |
Socket C       Conntrack         Listen L       Listen P      Listen A   Outbound A
                                               + app pool      + FD       + ephemeral ports
```

Every leg has **its own backlog, FDs, worker pool, connect timeout, and TCP tuple**. If the proxy accepts TCP and fails connecting upstream, **backend `LISTEN Recv-Q=0`** clears neither proxy nor upstream. Record where TCP terminates, where TLS terminates, and which host/namespace runs the app.

### 15.3. Step 3 — Lock Down Listener, Process, and Limits

On the serving host/namespace:

```bash
# Exact local port 443 of the API or proxy
sudo ss -lntp 'sport = :443'

# Real PID from process ownership; e.g., 2101
cat /proc/2101/limits
ls -U /proc/2101/fd | wc -l

# Relevant kernel parameters (read-only)
sysctl -n net.core.somaxconn
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n net.ipv4.tcp_syncookies
```

With multi-worker processes, sample **each relevant worker**. Record `Recv-Q`/`Send-Q` per **individual listener**. Never grab a random PID by process name alone; container/host namespaces must match.

### 15.4. Step 4 — Counters, Socket States, and Host Resources

```bash
# Time-stamped LISTEN lines and socket states
ss -lnt
ss -s
ss -Htan state syn-recv 'sport = :443'
ss -Htan state established 'sport = :443'
ss -Htan state close-wait 'sport = :443'

# Extended TCP counters; nstat behavior varies by version
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|SyncookiesSent)'

# Kernel file-handle accounting if readable
cat /proc/sys/fs/file-nr
```

Collect **multiple timestamped samples** during the fault rather than one snapshot after load drops. Align with app logs from the same window to distinguish `accept4` `EMFILE`, accept-loop stalls, and backend timeouts. Steadily growing `CLOSE_WAIT` points to app close lifecycles, not SYN backlogs.

### 15.5. Step 5 — Captures, Timeline, and Next Layers

Capture SYN/SYN-ACK/ACK/RST on client and server/gateway when authorized. Align with `ListenOverflows`/`SyncookiesSent` deltas and logs; if SYNs never reach the server, pivot back to routing/ACLs/LB/NAT; if SYNs arrive yet server handling stalls with a full queue, focus on accept queue/FDs. Once TCP/TLS succeed cleanly, move up to **HTTP queues, DB pools, and proxy upstreams** rather than continuing to tweak TCP knobs.

### 15.6. Step 6 — Responsible Recommendations and Post-Verification

Proposals must state: **which resource hit its cap, why arrival rose or drain slowed, exact PID/host/namespace, supporting data, and which fix addresses that mechanism**. Any adjustment to backlogs, FDs, workers, or timeouts requires owner approval, rollout/rollback, and control checks covering new/existing connections, TLS/HTTP, CPU/memory, and unaffected paths.

## 16. Read-Only Command Bundle for an Incident Window

**Do not run every command if fewer sources already isolate the layer.** Pick per permissions and keep probes brief; PIDs/IPs are examples:

```bash
# Host context and route
date -Is
hostname
ip -br addr
ip -4 route get 198.51.100.20

# Single local port / process
sudo ss -lntp 'sport = :443'
ss -s
ss -Htan state syn-recv 'sport = :443'
ss -Htan state close-wait 'sport = :443'

# Process limits and current FD count
cat /proc/2101/limits
ls -U /proc/2101/fd | wc -l

# Kernel limits/counters
sysctl -n net.core.somaxconn
sysctl -n net.ipv4.tcp_max_syn_backlog
sysctl -n fs.file-max
cat /proc/sys/fs/file-nr
nstat -az

# When service runs via systemd, read metadata if authorized
systemctl show api.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft

# Read windowed logs for exact service; avoid dumping entire journal
journalctl -u api.service --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:05:00' --no-pager
```

Standardize `date -Is`/timezone across client, LB, backend, and PCAPs. `journalctl` may contain credentials/tokens; filter tightly and restrict sharing to authorized channels. `ip route get` checks only the **host running the command**, not routes from other client subnets.

### 16.1. Repeated Sampling Guidelines

When monitoring systems like Prometheus/agents already exist, pull time series with labels (PID/port/ns). Otherwise, collect **time-bounded** `ss -lnt`/FD snapshots with timestamps. Never run unbounded `while true` loops, leave `watch` running indefinitely, or flood thousands of connections to force production backlogs full.

Document each tool's blind spots: `ss` sees only its namespace; `/proc/PID/fd` sees one process; `nstat` aggregates flows; packet captures can drop or see offload artifacts; app logs can stop writing if the process ran out of FDs to open log files.

## 17. Packet Capture: Separating SYN Backlog, Accept Queue, and Firewalls

### 17.1. Capturing Both Directions of the Handshake

```bash
# On server interface carrying live traffic; substitute exact interface/client IP
sudo tcpdump -ni eth0 -tttt -c 200 -s 128 \
  'tcp and host 203.0.113.25 and port 443'

# For IPv6 flows, filter by client IPv6 and right interface
sudo tcpdump -ni eth0 -tttt -c 200 \
  'ip6 and tcp port 443'
```

`-s 128` may trim certain TCP/TLS options yet generally keeps IP/TCP flags depending on encapsulation. If full captures are approved, enforce sensitive-payload rules. Never filter solely `dst port 443` if you need to see return SYN-ACKs/RSTs. Account for TSO/GRO/NAT/virtual NIC placement when interpreting packet captures.

### 17.2. Patterns to Correlate with `ss` and Counters

| Capture & Observation | Hypothesis Direction | Caveat |
|---|---|---|
| SYN sent yet never hits server ingress | Path/LB/firewall/conntrack | Not yet server accept queue |
| SYN arrives; no SYN-ACK; `SYN-RECV`/Syncookies pressure | SYN handling/host resource/filter | Need logs, flags, rate, source validity |
| SYN, SYN-ACK, ACK seen; server retransmits SYN-ACK; `LISTEN` queue full | Possible accept-queue overflow / ACK ignored | Check `ListenOverflows` deltas and kernel rules |
| Client connects cleanly yet TLS times out; app logs `EMFILE` | App failing to accept/allocate FDs | Match syscall logs + PID limits/FD counts |
| Immediate RST to SYN | No listener or active reject | Identify RST source (host firewall vs. LB) |
| TCP/TLS complete, HTTP 503 | Service reached HTTP layer | App/proxy/backend queues; possibly upstream FDs |

**A complete TCP handshake in a client PCAP does not guarantee the API app received the socket**, because kernels/proxies respond beforehand and accept-queue overflow creates varied symptoms. Confirm via `accept()`/app logs, socket queues, and request IDs.

### 17.3. Wireshark Display Filters for Handshakes and Retransmissions

```text
tcp.port == 443
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.stream == 7
```

Apply one display filter at a time rather than pasting all lines together. `tcp.stream` is local to the **current PCAP file**. Wireshark's retransmission flags are heuristics and do not prove a full backlog or exhausted server FDs. Correlate exact tuples and timestamps with kernel counters and app logs.

## 18. Sizing and Formulas: Backlog Cannot Replace Accept Rate

### 18.1. When Arrivals Exceed Acceptance Rate

Suppose in a lab, clients initiate **600 TCP handshakes/s**, while the process calls `accept()` at **400/s**, starting with an empty 256-slot queue. In a continuous approximation:

```text
Arrival λ = 600 connections/s
Acceptance μ = 400 connections/s
Net queue growth = λ − μ = 200 connections/s

Time to fill 256-slot queue ≈ 256 / 200 = 1.28 s
```

This is **purely an intuitive model**: TCP retransmits/SYN cookies, multiple workers/listeners, kernel admission, churn, bursts, and scheduling make live systems behave nonlinearly. If `μ < λ` persists, raising backlog from 256 to 4096 merely **delays saturation** from ~1.28 s to ~20.48 s without solving insufficient processing speed. You must raise accept capacity, curb arrivals, or add load-shedding/scaling.

### 18.2. Active Sockets Depend on Connection Lifetime

In steady state, Little's Law gives an approximation:

```text
Average concurrent connections ≈
    successful connection arrivals per second × average connection lifetime

Example: 100 connections/s × 30 s = 3,000 active connections
```

This measures **connection concurrency**, not accept-queue occupancy. If HTTP/2 multiplexes many requests per TCP connection, HTTP req/s differs from conn/s; if a proxy opens multiple upstream connections, each process holds a different FD count. Size **FDs and socket memory per process**, factoring in file/log overhead, idle keep-alives, DB pools, and spikes—never use 3,000 as a mandatory `somaxconn` setting.

### 18.3. Oversized Backlogs Increase Tail Latency When Apps Lag

A huge accept queue lets thousands of completed TCP handshakes sit waiting for `accept()`, causing requests to **age out and hit TLS/HTTP timeouts**. That is queueing/backpressure at the accept layer. SLOs cover not just "low `ECONNREFUSED`," but also **TCP connect success, accept-to-first-byte, TLS/HTTP p95/p99, memory/FDs, and fairness**.

If the app already buffers deep queues behind `accept()`, raising kernel backlogs pushes overload deeper. Measure **accept rate, request processing rate, worker occupancy, queue wait times, and retry storms**, then pick architectural controls accordingly.

## 19. Case Study A — Accept Queue Fills Because App Doesn't Call `accept()` Fast Enough

**Simulated context:** API `192.0.2.10:443` ran steadily, yet under traffic spikes new clients experience slow TCP connects or TLS timeouts while older keep-alive connections still respond. One team proposes raising `somaxconn` to 65535.

### 19.1. Same-Window Data (09:00–09:05)

```text
09:00:01  ss -lntp sport=:443   LISTEN Recv-Q=8   Send-Q=256 PID=2101
09:00:10  ss -lntp sport=:443   LISTEN Recv-Q=250 Send-Q=256 PID=2101
09:00:11  TcpExtListenOverflows delta +130; ListenDrops delta +130
09:00:11  app instrumentation: accept loop lag spikes, worker CPU core 100%
09:00:12  client SYN/SYN-ACK; ACK retransmission pattern per kernel
09:00:13  existing HTTP keep-alive requests partially succeed
```

Numbers are simulated. Watching `Recv-Q` approach `Send-Q` alongside rising overflow deltas when new-connection errors appear supports **accept-queue saturation**. Yet *why* the app stalled calling `accept()` still needs proof: CPU, GC, locks, thread pool, blocking I/O, FD limits, or `SO_REUSEPORT` imbalance.

### 19.2. Discriminating Checks

- `/proc/2101/limits` shows ample headroom and `accept4()` logs zero `EMFILE` → deprioritize FD exhaustion.
- Worker event loop blocked for 30 seconds on a synchronous call → explains `μ < λ` drop in accept rate.
- TCP captures + counters align in flow/time, though path firewall drops must still be excluded if any errors don't match.

### 19.3. Direction for Remediation

The app team inspects event-loop blocking, worker counts, and backpressure/admission controls; the network team checks LB distribution. Raising backlog serves only as a **short-burst buffer**, never fixing a stalled consumer. Never raise backlog, FDs, and workers simultaneously without isolating which change fixed the behavior.

**Post-verification:** new connections succeed under normal load, queue stays well below ceiling, overflow deltas stay near baseline, TLS/HTTP p95 meets SLOs, and CPU/memory/other paths remain healthy.

## 20. Case Study B — SYN Pressure and SYN Cookies with Low Accept Queue

**Context:** Gateway sees rising SYNs toward a service, yet `ss -lntp` shows low `LISTEN Recv-Q` and flat app FDs; many clients time out.

```text
09:20 SYN rate: sharp spike across L4 firewall
ss -lntp :443: Recv-Q=2 Send-Q=512
ss state syn-recv: count fluctuates; undercounts under SYN cookies
TcpExtSyncookiesSent: delta climbs rapidly
Server packet capture: many SYNs, many SYN-ACKs,
  many lack matching valid final ACK
Application accept rate: near baseline
```

**What is known:** Handshake pressure sits ahead of the accept queue; kernel SYN cookies activated. **What remains unknown:** legitimate client burst, NAT/source issues, return-path packet loss, SYN flood, SYN-ACK filtering, or ISP issues. Rising `SyncookiesSent` **does not prove an attack**, and low `Recv-Q` does not refute SYN request pressure.

**Next checks:** Inspect sources/destinations, per-tuple rates, return SYN-ACK/ACK across firewall/server, TCP retransmissions, and authorized security logs. Inspect `net.ipv4.tcp_max_syn_backlog` and `tcp_syncookies` only to understand behavior; never disable cookies, flip `tcp_abort_on_overflow`, or block entire client ranges without proof and policy approval.

**Sample conclusion:** "Handshake/SYN pressure occurred ahead of the accept queue; evidence does not yet prove FD exhaustion or an intentional SYN flood." Post-verification includes legitimate client TCP connect success rates alongside resilience against abnormal traffic.

## 21. Case Study C — Process Hits `RLIMIT_NOFILE`, `accept4()` Returns `EMFILE`

**Simulated context:** An Nginx/API proxy holds many inbound keep-alive connections; logs show `accept4() failed (24: Too many open files)` during peak hours while new clients get rejected or stall.

| Evidence | Simulated Example |
|---|---|
| `/proc/3400/limits` | Max open files soft=1024, hard=4096 |
| `ls /proc/3400/fd \| wc -l` | ~1015 entries at the same timestamp |
| Process PID 3400 log | `accept4() = -1 EMFILE` |
| `ss -lntp` | Listener still exists; `Recv-Q` climbs as app stops accepting |
| CPU | 40% (does not directly explain `EMFILE`) |
| `/proc/sys/fs/file-nr` | Host file table still has vast headroom |

### 21.1. Analysis

`EMFILE` is a **per-process FD limit**, not `somaxconn`. Once `accept4()` cannot allocate an FD, the app stops draining the accept queue; the queue then fills, causing client timeouts even though the chain **started at FD exhaustion**. Causal chain:

```text
FDs climb to soft limit
       |
accept4() -> EMFILE
       |
accept loop stalls / allocates no new FDs
       |
Recv-Q rises, ListenOverflows may climb
       |
new clients experience connect/TLS timeouts
```

Raising backlog alone merely stretches wait times; it never lets `accept4()` allocate an FD when slots are exhausted.

### 21.2. What to Do Before Proposing an FD Limit Increase

Classify **which FDs fill the table**: accepted client sockets, outbound DB/Redis sockets, log files, pipes/`eventfd`, or `CLOSE_WAIT` sockets. If usage fits valid concurrency (e.g., 900 long-lived clients each needing a socket), the owner can evaluate raising `LimitNOFILE` alongside worker counts and memory/socket capacity. If a leak exists, raising the limit merely lets the leak consume even more memory before failing.

**Post-verification:** Live process shows the updated limit, PID stays stable, `EMFILE` stops, FD headroom holds under peak, app/TLS/HTTP meet targets, and memory stays healthy. Never stop at checking `ulimit -n` in an admin shell.

## 22. Case Study D — `CLOSE_WAIT` Accumulates Because the App Never Closes Sockets

**Context:** A service pools outbound HTTPS/DB calls yet resource usage climbs hourly. `/proc/PID/fd` grows from 400 to 5,000 over hours; `ss` shows numerous `CLOSE_WAIT` sockets to upstream ports. Raising `nofile` lets it survive a few extra hours before failing again.

### 22.1. Discriminating Evidence

```text
T=08:00   PID=2101  FD=400   CLOSE_WAIT(local client->upstream)=20
T=10:00   PID=2101  FD=1900  CLOSE_WAIT=1500
T=12:00   PID=2101  FD=4900  CLOSE_WAIT=4500

App logs:
  upstream peer closed after request (sent FIN to client)
  app failed to close outbound socket in error handling path
FD limit:
  soft=5000; subsequent open()/socket() fails with EMFILE
```

`CLOSE_WAIT` means local TCP **received FIN from the peer** yet the local app hasn't closed the socket; large numbers pinned to one PID and climbing steadily strongly signal a **lifecycle/cleanup bug**. Never judge from a single snapshot, as a few brief `CLOSE_WAIT` sockets are normal.

### 22.2. Do Not Fix with `tcp_fin_timeout` or Clearing `TIME_WAIT`

`CLOSE_WAIT` waits strictly for **application `close()`**, not `tcp_fin_timeout` which governs other closing paths. Tuning `tcp_fin_timeout` or `tcp_tw_reuse` cannot force an app to call `close()`. Audit exception/timeout code paths, connection pool disposal, use-after-close paths, and app logs; verify PIDs in case sidecars or FD passing share sockets.

**Post-verification:** After deploying and testing the code fix, `CLOSE_WAIT`/FD counts remain bounded across load cycles, outbound calls succeed, inbound accepts see zero `EMFILE`, and raising file limits isn't used as a band-aid.

## 23. Case Study E — Global `ENFILE`: Multiple Processes Fail Simultaneously

**Simulated context:** A Linux host runs multiple services and agents; during a short window, both the API and an unrelated daemon fail opening files. An engineer raises `LimitNOFILE` solely on the API, yet errors persist.

```text
API PID 2101:       open("/path/log") -> ENFILE
Agent PID 4002:     socket(...)      -> ENFILE
API FD count:       600 / soft limit 8192
Agent FD count:     220 / soft limit 4096
/proc/sys/fs/file-nr: allocated file handles near fs.file-max
Kernel log:         file table / allocation pressure matches timestamps
```

**Distinction:** `ENFILE` hits the system-wide limit on file objects; `EMFILE` hits a per-process FD table limit. Multiple independent processes hitting `ENFILE` alongside `file-nr` near ceiling strongly supports host-wide exhaustion rather than one API's `nofile`.

**Limitations:** `file-nr` reflects kernel accounting, `fs.file-max`, and available memory; handle exhaustion often pairs with memory/cgroup pressure. Never raise `fs.file-max` before identifying **which process or object type drove the growth**—whether a leaking daemon, eBPF/sidecar, or valid load jump.

**Post-verification:** `ENFILE` ceases across all processes, file table maintains headroom, and memory/workloads remain stable across peaks. Raising only the API's soft limit does not solve host-wide exhaustion.

## 24. Case Study F — Heavy `TIME_WAIT` and Outbound Port Exhaustion, Not `EMFILE`

**Context:** Service A opens a fresh TCP connection to backend `198.51.100.20:443` per request without keep-alive pooling. At peak, A's `TIME_WAIT` count spikes; outbound `connect()` returns `EADDRNOTAVAIL`, while inbound listener `Recv-Q` is low and A's FDs sit well below soft limit.

| Simulated Observation | Result |
|---|---|
| Syscall error | `connect() -> EADDRNOTAVAIL` |
| Inbound LISTEN | `Recv-Q=0 Send-Q=512` |
| A's FD count | `1200 / soft limit 8192` |
| Outbound state | Huge `TIME_WAIT` count to same backend IP:port |
| Source port range | Bounded; inspect live `ip_local_port_range` |
| NAT gateway | May also suffer port/mapping exhaustion |

**Analysis:** The bottleneck is **outbound tuple/port allocation and reuse**, not the accept backlog. `TIME_WAIT` entries live in kernel TCP state post-close without consuming a process FD each. Reading `ss -s` "100,000 TCP" and proposing higher `nofile` targets the wrong layer.

**Direction:** Evaluate connection pooling, HTTP keep-alive/HTTP2 multiplexing, destination tuples/source IPs, NAT capacity, retry storms, and timeout policies, then adjust architecturally. Avoid ad-hoc `tcp_tw_reuse`, slashing `TIME_WAIT`, or expanding ephemeral ranges in production—each carries risks depending on kernel/path/NAT.

**Post-verification:** Outbound requests succeed at peak, `EADDRNOTAVAIL` stops, connection reuse works, memory/socket states stabilize, and other traffic stays unaffected.

## 25. Case Study G — Gateway Conntrack Full While Server `ss` Looks Empty

**Context:** Internet clients send SYNs to an API behind NAT/firewall F. Users see TCP connect timeouts, yet the server shows only a handful of TCP connections and an empty accept queue.

```text
Client:     SYN to public VIP 203.0.113.25:443; no SYN-ACK
Firewall F: nf_conntrack_count near nf_conntrack_max,
            logs "table full, dropping packet" (illustrative)
Server:     ingress capture sees none of those SYNs
ss -lntp:   API LISTEN Recv-Q=0 Send-Q=512
API FDs:    ample headroom
```

**Explanation:** Packets drop **before reaching the Linux listener**, corroborated by conntrack/firewall evidence. Raising `net.core.somaxconn` on the API **does not change** F's conntrack capacity. Have the firewall owner inspect abnormal traffic, session aging, NAT mappings, SYN policies, hardware/offloads, and exact cgroups/zones; never flush the whole conntrack table as doing so severs valid sessions.

**Post-verification:** Client TCP connects reach the server, F's counters/error logs stabilize, CPU/memory and healthy NAT sessions continue; always note whether `count`/`max` came from **the exact firewall/namespace** rather than another Linux host.

## 26. Case Study H — Inspecting the Wrong Namespace/Process and `SO_REUSEPORT` Imbalance

**Simulated context:** Public `api.lab.test:443` terminates at a proxy on host H, which forwards into container A on port 8080. Multiple worker processes in container A bind `SO_REUSEPORT`. One worker is blocked near its FD limit while sibling workers sit idle.

### 26.1. Why One Host `ss` Snapshot Misleads

```text
External Client -> Host H:443 -> Reverse proxy P -> Container A:8080

Host ss -lntp :443:
  proxy P LISTEN Recv-Q=0 Send-Q=1024

Container A namespace, port 8080:
  worker 1 LISTEN Recv-Q=250 Send-Q=256  CPU=100% FD near limit
  worker 2 LISTEN Recv-Q=0   Send-Q=256  CPU=20%  FD headroom
  worker 3 LISTEN Recv-Q=1   Send-Q=256  CPU=15%  FD headroom
```

Host `ss` proves only that the **frontend listener** accepts cleanly; the backend can still be overwhelmed. With `SO_REUSEPORT`, the kernel distributes connections across listeners, yet balancing depends on implementation and workload; one stalled worker can saturate its own accept queue while sibling workers stay free.

### 26.2. Checks

- Confirm exact **host PID/container PID/namespace**, local port 8080, and individual worker sockets; never sample one random PID.
- Compare `Recv-Q`/`Send-Q` per listener, FDs/limits per worker, CPU/event-loop lag, successful accept rates, and proxy upstream logs.
- Capture **`proxy→backend` connections**, not just the healthy `client→proxy` leg.
- Check load distribution, worker scheduling, `SO_REUSEPORT` config, and LB health per owner.

**Post-verification:** Workers accept evenly under normal load, proxy upstream errors fall, client TCP/TLS/HTTP succeed end-to-end, and both IPv4/IPv6 paths remain intact if supported.

## 27. Decision Tree: Backlog, FD, or Socket Resource?

```mermaid
flowchart TD
    A["New client connects time out/refused or HTTP slows"] --> B["Confirm FQDN/IP, source, 5-tuple, time, proxy/LB"]
    B --> C{"Does SYN reach Linux listener?"}
    C -->|"No"| D["Check DNS, route, firewall/NAT/conntrack, LB"]
    C -->|"Yes"| E["Check SYN-ACK/ACK, LISTEN Recv-Q/Send-Q, TcpExt counters"]
    E --> F{"Accept queue near ceiling, ListenOverflow rising?"}
    F -->|"Yes"| G["Check accept rate/workers, CPU, EMFILE, reuseport"]
    F -->|"No"| H{"SYN-RECV/SyncookiesSent rising?"}
    H -->|"Yes"| I["Check SYN pressure, packet loss, handshake path, security"]
    H -->|"No"| J["Check process logs and TLS/HTTP timings"]
    G --> K{"App logs EMFILE?"}
    K -->|"Yes"| L["/proc/PID/fd, RLIMIT_NOFILE, CLOSE_WAIT, leaks"]
    K -->|"No"| M["Worker/event-loop/backpressure, app queues"]
    J --> N{"App outbound connect hits EADDRNOTAVAIL?"}
    N -->|"Yes"| O["Ephemeral ports, TIME_WAIT, NAT, connection pools"]
    N -->|"No"| P["Backend/HTTP/TLS, CPU/memory, ENFILE/ENOBUFS"]
    D --> Q["Document evidence and open hypotheses"]
    I --> Q
    L --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Owner-approved change + rollback; recheck TCP/TLS/HTTP & resources"]
```

**Remember:** The diagram classifies **the layer and next measurement**, without automatically proving root cause. An incident can begin with an FD leak that subsequently fills the accept queue, or a full firewall conntrack table can drop traffic while server queues look pristine. Keep findings anchored to a **time-ordered causal chain**.

### 27.1. Minimal Hypothesis Table

| Observation | What Else to Measure | What NOT to Change Immediately |
|---|---|---|
| `Recv-Q ≈ Send-Q` | `ListenOverflow` delta, accept rate, worker CPU, app `EMFILE` | Raising `somaxconn` on all hosts |
| High `SYN-RECV` | Return SYN-ACK/ACK path, `SyncookiesSent`, source validity | Disabling SYN cookies |
| FDs near soft limit | FD breakdown, lifecycles, `CLOSE_WAIT`s, app syscall errors | Raising limits 100x and ignoring leaks |
| High `TIME_WAIT` | Outbound 4-tuples, connect errors, local port availability | Arbitrarily lowering kernel `TIME_WAIT` |
| High `ss -s` TCP total | Breakdown by state/PID/ns, traffic model, memory | Assuming all entries are app FDs |
| TLS/HTTP timeout after TCP OK | App/proxy workers, backend pools, PMTU, queues | Raising listen backlog first |

## 28. Practice Exercises with Answers

**Exercise 1.** `ss -lnt` on Linux prints `LISTEN Recv-Q=120 Send-Q=128`. Are those 120 bytes received and 128 bytes sent?

*Answer:* No. For TCP **`LISTEN`**, `Recv-Q` is normally connected sockets awaiting `accept()`, and `Send-Q` is the effective accept backlog cap. Take multiple samples plus `ListenOverflows` deltas to verify whether the queue actually overflowed during the fault.

**Exercise 2.** A service calls `listen(fd, 4096)`, yet `somaxconn` is `512`. Will the kernel definitely grant a 4096 accept backlog?

*Answer:* No. Linux clamps `listen(backlog)` by `somaxconn` and implementation rules. Read `ss -lnt` on the live listener to see the effective limit instead of trusting app config alone.

**Exercise 3.** Why are SYN backlog and accept queue different?

*Answer:* SYN backlog tracks incomplete handshakes; accept queue holds completed handshakes waiting for `accept()`. On modern Linux, `listen(backlog)` governs the accept queue; `tcp_max_syn_backlog` and SYN cookies handle pre-accept request state.

**Exercise 4.** `ss -nt state syn-recv` shows 2,000 entries while `LISTEN Recv-Q=0`. Can you claim the app accepted 2,000 connections?

*Answer:* No. `SYN-RECV` is pre-accept handshake state. Counts can reflect legitimate bursts, loss, or abnormal floods; inspect SYN/SYN-ACK/ACK captures, SYN cookie counters, and traffic sources.

**Exercise 5.** `TcpExtSyncookiesSent` rises rapidly. Is "active intentional SYN flood" proven?

*Answer:* Not yet. That counter indicates **SYN queue pressure/fallback**, not traffic intent. Check source distributions, packet rates, ACK completion, firewall logs, and historical baselines.

**Exercise 6.** `TcpExtListenOverflows` rises alongside `LISTEN Recv-Q` near `Send-Q`. Does that mean every client failure comes from server backlog?

*Answer:* No. It evidences accept-queue pressure during that window; still correlate exact backends, PIDs/namespaces/flows, and rule out DNS/firewall/TLS failures. Host counters aggregate across listeners.

**Exercise 7.** Why doesn't `Recv-Q=0` at sample time prove the queue never filled?

*Answer:* The queue can fill and drain in a short burst between samples. Inspect time series, kernel overflow/drop counters, app accept latency, and client timelines.

**Exercise 8.** An engineer's shell shows `ulimit -Sn=1024`; the systemd API PID shows `Max open files soft=65536`. Which limit governs API `accept()`?

*Answer:* The **live API process's** soft limit in `/proc/PID/limits`; interactive shell limits do not govern processes launched by separate managers.

**Exercise 9.** How do `EMFILE` and `ENFILE` differ?

*Answer:* `EMFILE` is a **per-process FD limit**; `ENFILE` indicates **system-wide file handles/file table exhaustion**. Verify syscall errors, PID FDs/limits, and host `file-nr`/`fs.file-max` accordingly.

**Exercise 10.** A process holds 980 FDs with soft `RLIMIT_NOFILE=1024`. Can it definitely accept 44 more clients?

*Answer:* No. Snapshot headroom is roughly 44 FDs, yet the app also opens logs, pipes, upstream sockets, and `timerfd` handles; one client may take multiple resources, and FDs fluctuate between checks.

**Exercise 11.** Does `lsof -nP -p PID | wc -l` equal the exact numbered FD count of that PID?

*Answer:* No. `lsof` prints non-FD lines like `cwd`, `rtd`, and `mem`, plus permissions and churn affect snapshots. Count entries in `/proc/PID/fd` for exact FD slots, and use `lsof` to classify types.

**Exercise 12.** `accept4()` returns `EMFILE`, then `LISTEN Recv-Q` climbs and clients time out. Where did the chain start?

*Answer:* Likely **FD exhaustion prevented the accept loop from allocating new FDs**, causing the accept queue to back up and overflow. Raising backlog won't cure `EMFILE`; classify FDs, check for leaks, and size limits/capacity properly.

**Exercise 13.** Why is steadily climbing `CLOSE_WAIT` over hours on one process suspicious?

*Answer:* The peer sent FIN, yet the local app never called `close()`; long-term buildup paired with rising FDs suggests a lifecycle/cleanup bug. Inspect socket owners and error paths; a few short-lived `CLOSE_WAIT` entries are normal.

**Exercise 14.** Should you adjust `tcp_fin_timeout` to fix a `CLOSE_WAIT` leak?

*Answer:* Not directly. `CLOSE_WAIT` awaits **application `close()`**, not TCP `TIME_WAIT` timers. Fix code cleanup/pooling and verify FDs afterward.

**Exercise 15.** `ss -s` lists 50,000 `TIME_WAIT` entries while the API holds 700 FDs out of 8192. Can you claim the API consumes 50,000 FDs?

*Answer:* No. `TIME_WAIT` objects are held by the kernel **after FDs close**, and `ss -s` aggregates sockets across all processes/flows in the namespace. Scope by tuple/PID before concluding.

**Exercise 16.** Outbound `connect()` to a backend fails with `EADDRNOTAVAIL`, while inbound `LISTEN Recv-Q` stays 0. Top hypothesis?

*Answer:* Exhausted outbound source IP/ephemeral port/tuple allocations or NAT port mappings; check `ip_local_port_range`, source IPs, connection pooling, `TIME_WAIT`, and NAT gateways rather than blaming `somaxconn`.

**Exercise 17.** A service runs 6 workers with distinct FDs and sockets. Why not inspect only `MainPID`?

*Answer:* `MainPID` may be a master holding minimal FDs while workers own accepted sockets or `SO_REUSEPORT` listeners. Map roles/PIDs and inspect **every worker**.

**Exercise 18.** SYNs reach a firewall whose conntrack table is full and never reach the server. Will raising `tcp_max_syn_backlog` on the server help?

*Answer:* No. Packets never reach the server TCP stack; investigate conntrack/drops on the firewall/NAT with its owner.

**Exercise 19.** An app receives 600 new connections/s, accepts 400/s, with an initially empty 256-slot queue. Compute time to saturation in the simple model.

*Answer:* Net growth = 200 connections/s; `256 / 200 = 1.28 s`. Live systems involve bursts, SYN cookies, multiple workers, kernel policies, and closes; this simply illustrates why larger backlogs fail when sustained arrival exceeds service rate.

**Exercise 20.** A process averages 100 new TCP connections/s with 30 s lifetime. Approximate concurrency per Little's Law?

*Answer:* `100 × 30 = 3,000` active connections assuming steady state and matching lifetimes. That is active concurrency, not the `somaxconn` backlog setting; per-process/worker FD counts vary.

**Exercise 21.** Will raising `net.core.netdev_max_backlog` definitely stop accept overflows?

*Answer:* No. `netdev_max_backlog` sits in pre-TCP packet processing; accept backlog belongs to the listening socket. Tune only the mechanism backed by evidence.

**Exercise 22.** Client TCP connect succeeds and proxy returns HTTP 503 while backend `LISTEN Recv-Q=0`. Is FD exhaustion ruled out?

*Answer:* No. The proxy's upstream leg may be hitting `EMFILE`, ephemeral port exhaustion, or worker pool saturation, preventing requests from reaching the backend. Inspect **both `client→proxy` and `proxy→backend`**.

**Exercise 23.** A Linux service holds 15,000 `ESTABLISHED` sockets and high FD usage. Is that definitely a leak?

*Answer:* Not immediately. Long-lived WebSockets/keep-alives may match design. Inspect lifetimes, request rates, owners, close behavior, memory, and headroom; leaks show FDs climbing out of proportion to live traffic without recovering.

**Exercise 24.** Kernel `file-nr` reports 0 in its second column. Does that mean zero free FD slots remain?

*Answer:* No. Column 2 tracks allocated-but-unused file handles under traditional accounting and remains 0 on many modern kernels. Read all three columns alongside limits and load rather than mistaking it for free slots.

**Exercise 25.** After raising `LimitNOFILE` for a service, `systemctl show` prints 65536 while `/proc/PID/limits` still shows 1024. Can you close the ticket?

*Answer:* No. The live running process still enforces 1024—either it hasn't been restarted/reloaded, overridden itself, or you read the wrong PID. The owner must verify rollout, process identity, and under-load accept/FD metrics before closing.

## 29. Backlog/FD/Socket Incident Report Template

### 29.1. Evidence Collection Sheet

| Field | Sample Entry (All Numbers Simulated) |
|---|---|
| Ticket and time | INC-LINUX-009, 2026-12-08T09:00:00+07:00 → 09:10 |
| Responsible teams | API Platform, Linux Operations, Network team |
| Symptom | New TCP connections to API intermittently time out; old keep-alives still run |
| Blast radius | C1/C2 via LB A; frontend B unaffected |
| FQDN/IP/port | `api.lab.test` → VIP `192.0.2.10:443/TCP` |
| TCP path | Client → LB frontend → API container port 8080 |
| Where client stalls | Client→LB TCP OK; proxy→backend connect retries/timeouts |
| Backend host/namespace | Host H1, container namespace A, worker PID 2101 |
| Backend listener | `0.0.0.0:8080 LISTEN`, `Recv-Q=250 Send-Q=256` |
| Kernel counters | `TcpExtListenOverflows` delta +130 in 10 s (namespace scope noted) |
| Process FDs | 1015 FDs, soft nofile 1024, hard nofile 4096 |
| App syscall/log | `accept4() = -1 EMFILE` in same window |
| TCP states | Many accepted ESTABLISHED; CLOSE_WAIT slightly up / unconfirmed |
| CPU/memory | CPU 50%, no OOM; check accept-loop lag |
| SYN/SYN-ACK/ACK | Capture shows backend handshake with retransmits during queue pressure |
| DNS/routing/firewall | No matching drops found ahead of backend in window |
| Strongest hypothesis | FD exhaustion prevents worker from accepting, driving accept queue to ceiling |
| Unproven | Whether FD growth is a leak vs. legitimate keep-alive concurrency; sibling worker states |
| Change to evaluate | Classify FDs, fix cleanup/pooling; raise `LimitNOFILE` if capacity sizing warrants |
| Change/rollback | Owner ID/approval; baseline and rollback triggers documented |
| Post-verification | Zero `EMFILE`; FD headroom, accept Q/overflows stable; TCP/TLS/HTTP p95 healthy |
| Other checks | Verify IPv4/IPv6 and other LB backends if applicable |

**This is an educational sample, not a production log.** Never mark `root cause = FD leak` simply because a PID hit its limit; legitimate traffic may simply exceed configured limits. If app logs or PID FD counts are missing, write **UNKNOWN** and note the missing test rather than guessing.

### 29.2. Writing Reproducible Conclusions

> During 09:00–09:10, backend API worker PID 2101 held 1015 FDs against a 1024 soft limit while logs recorded `accept4() -> EMFILE`. Concurrently, listener port 8080 in namespace A saw `Recv-Q` climb near `Send-Q=256` alongside rising kernel `ListenOverflows`. Client→LB TCP succeeded while `proxy→backend` timed out. This evidence chain supports **worker FD exhaustion impairing accept throughput and saturating the backend accept queue**. Classify FD types to separate legitimate load from leaks, then apply an owner-approved fix with rollback rather than blindly raising kernel backlogs.

If only `Recv-Q=250/256` was seen without logs, state more cautiously: "Listener faces accept-queue pressure; unclear whether slow accepts stem from CPU, FDs, worker deadlock, or burst. Measure `accept()` rate, `ListenOverflows` deltas, process FDs, and worker metrics."

If only `ss -s` total TCP is high, **never** call it "file descriptors exhausted" without checking process limits and FD counts.

### 29.3. Controlling Changes per Root Cause

| Confirmed Root Cause | Owner-Approved Options to Consider | Must Verify Afterward |
|---|---|---|
| Slow accept loop from blocking/starvation | Code fix, scale workers/replicas, backpressure, load balancing | Accept latency, CPU, fairness, TLS/HTTP |
| Brief valid burst exceeding accept queue | Tune app accept speed, controlled backlog/`somaxconn` sizing | No jump in tail latency/FDs/memory |
| SYN request pressure | Review ACL/SYN policies/sources, SYN cookies per design | Legitimate TCP success, security intact |
| App FD leak | Fix `close()`/pool disposal, add lifecycle metrics | FDs stay bounded across multiple peaks |
| Valid FD concurrency exceeds soft limit | Capacity plan, raise per-service limit aligned with memory/workers | Live process limit, FD headroom, zero `EMFILE` |
| Global `ENFILE` | Find leaking process/object growth, host file-table/memory plan | All processes recover, zero `ENFILE` |
| Ephemeral port/tuple exhaustion | Reuse connections, curb retry storms, NAT/source IP design | Outbound connects and pool latency |
| Upstream conntrack full | Review session capacity/aging, traffic/counters, device policy | NAT gateway stable, valid flows intact |

**Never deploy a "combo" of 10 sysctl tweaks at once**: doing so ruins attribution, risks new security/resource bugs, and complicates rollback. Every change needs a single hypothesis, scoped target, and success metrics.

### 29.4. Post-Verification Across Protocols and Resources

One successful `curl` after a restart **does not close an incident**; restarts temporarily clear FDs and socket queues. Re-verify when representative load returns (without stressing production outside authorization):

1. **TCP:** new connects succeed, SYN/ACK/RST patterns look normal, queue/`ListenOverflow` deltas hold steady.
2. **FDs:** live processes/workers retain headroom, FDs do not leak over time, zero `EMFILE`/`ENFILE`.
3. **Application:** TLS handshakes, HTTP responses/request IDs, and real login/transaction flows meet p95/p99 SLOs.
4. **Dependencies:** `proxy→backend`/DB/Redis pools avoid exhausting ephemeral ports or connection pools.
5. **Host:** CPU/memory/socket buffers, kernel counters, cgroup limits, and process restarts remain normal.
6. **Regression:** previously healthy sources, IPv4/IPv6, VLAN/VPN paths, and unauthorized access blocks remain compliant.

Never open tens of thousands of synthetic connections against a live service to "prove capacity" without explicit authorization, rate caps, monitoring, and stop criteria.

## 30. Diagnostic Checklist and Closing Takeaway

- [ ] Recorded timestamp with timezone, client/source, live FQDN/IP, port/protocol, VIP/LB/proxy, and blast radius.
- [ ] Pinpointed failure at **DNS, SYN/TCP connect, TLS, or HTTP** rather than lumping everything as "Linux socket error."
- [ ] Mapped hops **`client→proxy/LB→backend→dependency`** with separate tuples and namespaces.
- [ ] Identified the listening socket on the **exact host, PID/worker, port, and network namespace**.
- [ ] Distinguished TCP **SYN/request queue** from **accept queue**; `listen(backlog)` on modern Linux primarily governs the accept-ready queue.
- [ ] Understood `LISTEN` **`Recv-Q` = current accept queue, `Send-Q` = effective limit** per Linux/ss version.
- [ ] Compared multiple `Recv-Q`/`Send-Q` snapshots during the fault instead of one post-load check.
- [ ] Measured `TcpExtListenOverflows`/`ListenDrops` deltas in the exact host/namespace/window.
- [ ] Checked `SYN-RECV`, `SyncookiesSent`, and handshake captures when suspecting SYN pressure; never treated one counter as proof of attack.
- [ ] Did not confuse `net.core.netdev_max_backlog` with listener backlog or `tcp_max_syn_backlog`.
- [ ] Checked **live process soft/hard `RLIMIT_NOFILE`**, never treating SSH shell `ulimit -n` as proof.
- [ ] Mapped process roles and **every worker** in multi-process or `SO_REUSEPORT` services.
- [ ] Counted FDs via `/proc/PID/fd` on the right PID with timestamps rather than raw `lsof | wc -l`.
- [ ] Classified FDs across accepted/outbound sockets, files, pipes, `eventfd`/`epoll`, and other handles if needed.
- [ ] Separated **per-process `EMFILE`** from **system-wide `ENFILE`** and `ENOBUFS`/`ENOMEM`.
- [ ] Checked `fs.file-max`, `fs.nr_open`, and `file-nr` when suspecting global exhaustion without conflating file objects and FDs.
- [ ] Distinguished TCP `LISTEN`, `SYN-RECV`, `ESTABLISHED`, `CLOSE-WAIT`, and `TIME-WAIT` lifecycles.
- [ ] Did not treat `TIME_WAIT` counts as app FDs; checked outbound 4-tuples and ephemeral ports on `EADDRNOTAVAIL`.
- [ ] On growing `CLOSE_WAIT`, checked app close/cleanup paths and FD growth instead of editing `tcp_fin_timeout`.
- [ ] Checked upstream conntrack/firewalls, routing, and SYN arrival before blaming server backlogs.
- [ ] Accounted for socket memory, CPU/event loops, worker pools, cgroup memory/pids, and app queues.
- [ ] Correlated bidirectional captures with **time-aligned** kernel counters and app syscall/logs rather than Wireshark colors.
- [ ] Compared `accept()` rate vs. arrival rate; recognized larger backlogs cannot cure sustained overload.
- [ ] Used strictly read-only commands and bounded authorized probes; avoided SYN floods, flushing conntrack, restarts, or speculative sysctl edits.
- [ ] Separated observations, hypotheses, unmeasured gaps, and proven causes in the report.
- [ ] Ensured changes have an owner, scope, and rollback; re-verified TCP/TLS/HTTP, FDs/sockets, host resources, and control paths.

### Key Takeaway

**Backlog is the queue awaiting application `accept()`, FD is the per-process handle limit, and socket count reflects kernel connection states in an observed scope.** They interact closely yet **are never interchangeable**. A process hitting `EMFILE` can stall `accept()` and fill the queue; a SYN flood can stress request state while app FDs remain low; thousands of `TIME_WAIT` entries consume zero app FDs; and a full upstream conntrack table blocks SYNs before they ever reach the server.

A reliable investigation **pins down the failing flow → finds the exact listener/PID/namespace → measures `Recv-Q`/`Send-Q` and counter deltas → inspects `RLIMIT_NOFILE`/FD counts/socket states → correlates SYN/ACK, kernel/app logs, and host resources → applies only evidence-backed, approved fixes and re-verifies TCP/TLS/HTTP alongside control references**. Avoid reflexively bumping limits; fix the underlying mechanism keeping queues un-drained or handles un-freed.
