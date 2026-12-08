# Observing Process, Memory, Files, and Network Connections of an Application

When an application runs, the operating system allocates resources and tracks its state: which **process** is executing, what **memory** it uses, which **files** are open, and which **sockets** are listening or exchanging data over the network. Observing these resources is a foundational skill when investigating performance, diagnosing hangs, verifying a service has started, or resolving "address/port already in use" errors.

This practice lesson belongs to the **Fundamentals Practice** chapter of **Computer Science Fundamentals**. You will apply knowledge of information representation, data structures, algorithms, operating systems, and computer networks to **measure and explain real signals of the same application**. We create a simple Python program and observe it using built-in tools on Linux, macOS, or Windows.

**After this lesson, you will be able to:**

1. Locate the exact process by PID and identify its state, parent process, uptime, and CPU usage.
2. Distinguish virtual memory size, resident memory, and common memory counters.
3. Identify open files, file descriptors/handles, and the relationship between file paths and processes.
4. Associate a TCP connection or listening port with its owning process.
5. Perform a **before – during – after** observation sequence around a network request and explain the results.
6. Use measurements to verify hypotheses and avoid false diagnostic conclusions.

> **Scope:** This lesson uses a test application run by you on your personal machine, listening only on `127.0.0.1`. The commands here are strictly observational; never scan or interfere with other people's processes. Tool names and access permissions may vary across OS versions.

## 1. Four Resource Categories to Observe

### 1.1. A Process Is Not Identical to a Program File

A **program** is stored code and data, such as `observe_app.py`. A **process** is an executing instance of a program, with state and resources managed by the operating system.

A process typically has:

- **PID (process identifier):** an ID assigned by the OS while the process exists.
- **PPID (parent process identifier):** PID of the parent process, when exposed by the OS.
- **Threads:** schedulable execution units within the process; one process may have multiple threads.
- **Virtual address space:** address ranges usable for code, data, heap, stack, and memory mappings.
- **Resource handles:** file descriptors on Unix systems or handles on Windows for accessing files, sockets, and other objects.
- **State:** running, waiting/sleeping, stopped, or terminated depending on the OS process model.

Running `observe_app.py` twice creates **two distinct processes**, even from the same file. PIDs can be **reused after a process exits**; for long-term investigation, record start time and application version as well.

### 1.2. Memory Is Represented by Multiple Distinct Numbers

No single "Memory" column describes everything:

| Metric | Meaning | What Not to Infer |
|---|---|---|
| **VSZ/VIRT/Virtual size** | Amount of virtual address space mapped or reserved as reported by the OS/tool | Not all of those bytes reside in RAM |
| **RSS (resident set size)** | Estimated size of process memory pages currently resident in RAM | Not all RAM belongs exclusively to this process; may include shared pages |
| **Working set (Windows)** | Process memory pages currently in physical memory as defined by Windows | Not strictly equivalent to "private memory" |
| **Private bytes / private commit** | Private memory committed to the process per that counter | Not necessarily occupying that much physical RAM at measurement time |
| **CPU time** | Cumulative CPU time consumed over the process's lifetime | Not instantaneous CPU percentage |
| **CPU %** | CPU utilization ratio over a sampling interval per tool convention | Not always directly comparable across tools with different normalization |

Allocating `16 MiB` in code does not mean RSS rises by exactly `16 MiB`: interpreter overhead, shared memory, page alignment, allocator behavior, system memory pressure, and sampling timing all play a role. **Writing data into each page** makes the test produce a more clearly observable change.

### 1.3. Both Files and Sockets Go Through OS Resource Mechanisms

When a program opens a log file, the OS grants the process a **file descriptor** (Unix) or a **handle** (Windows). The process reads/writes through that resource until closed or terminated, depending on the OS.

A **socket** is likewise an OS-managed object for network communication. A TCP service may have a socket in the `LISTEN` state (awaiting connections). When a client connects, the service typically creates or accepts another socket in the `ESTABLISHED` state for data transfer. Connection states can change rapidly, so a point-in-time snapshot may not catch every connection.

~~~mermaid
flowchart TD
    P[Python process with PID] --> M[Address space and memory pages]
    P --> F[Open handle / file descriptor to log file]
    P --> L[TCP LISTEN socket at 127.0.0.1:PORT]
    C[Browser or HTTP client] -->|TCP over loopback| L
    L --> S[Socket exchanging data with client]
    P -->|Writes on request| F
~~~

The arrows above depict logical relationships. A real TCP connection has two endpoints coordinated by the OS network stack; the `LISTEN` socket is not the same object as the `accept`ed connection socket.

## 2. Setting Up the Observation Environment

### 2.1. Minimum Requirements

You need:

- A Windows, Linux, or macOS machine with a terminal (PowerShell, Terminal, or equivalent shell).
- Python 3 on PATH. On some machines use `python3`, `python`, or `py -3`.
- Permission to inspect **processes you launched yourself**.
- A browser or HTTP client to send requests to `127.0.0.1`.

This practice uses **only the Python standard library**; no external packages are required. OS utilities like `lsof` or `ss` may not be preinstalled. If a tool is missing, use an alternative from the corresponding command table.

Open **two terminal windows**. Terminal A runs the test application; Terminal B runs observation commands. Keep Terminal A running throughout the steps.

### 2.2. Creating a Small Observable Program

Save the following as `observe_app.py` in your practice directory.

~~~python
"""Observable program for processes, memory, files, and loopback TCP."""
import os
import socket
import tempfile
from pathlib import Path

MIB = 1024 * 1024


def touch_pages(block):
    """Write 1 byte per 4 KiB page so memory is actually faulted in."""
    for offset in range(0, len(block), 4096):
        block[offset] = 1


# Retain a large memory region for the entire runtime.
base_memory = bytearray(16 * MIB)
touch_pages(base_memory)
extra_memory = None

pid = os.getpid()
log_path = Path(tempfile.gettempdir()) / f"cs-observe-{pid}.log"

# Keep both the log file and socket open for observation.
with log_path.open("a", encoding="utf-8", buffering=1) as log:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))  # Port 0: OS selects a free port.
        server.listen(5)
        port = server.getsockname()[1]

        log.write(f"START pid={pid} port={port}\n")
        print(f"PID={pid}", flush=True)
        print(f"PORT={port}", flush=True)
        print(f"LOG={log_path}", flush=True)
        print("Open http://127.0.0.1:PORT/ or /grow (substitute PORT).")
        print("Press Ctrl+C in this terminal to stop.")

        try:
            while True:
                connection, peer = server.accept()
                with connection:
                    connection.settimeout(3)
                    try:
                        request = connection.recv(1024)
                        first_line = request.split(b"\r\n", 1)[0]

                        if first_line.startswith(b"GET /grow "):
                            if extra_memory is None:
                                extra_memory = bytearray(8 * MIB)
                                touch_pages(extra_memory)
                            response_body = b"GROWN"
                        else:
                            response_body = b"OK"

                        response = (
                            b"HTTP/1.1 200 OK\r\n"
                            b"Content-Type: text/plain\r\n"
                            b"Connection: close\r\n"
                            b"Content-Length: "
                            + str(len(response_body)).encode("ascii")
                            + b"\r\n\r\n"
                            + response_body
                        )
                        connection.sendall(response)
                        log.write(
                            f"REQUEST peer={peer} "
                            f"line={first_line!r} "
                            f"bytes={len(request)}\n"
                        )
                    except OSError as exc:
                        log.write(f"NETWORK_ERROR {type(exc).__name__}\n")
        except KeyboardInterrupt:
            print("\nStopping application as requested.")
~~~

**The program intentionally performs four actions:**

1. Starts as **one process** and prints `PID`.
2. Allocates `16 MiB` of memory and touches its pages so RSS/working set increases visibly. On the first `/grow` request, allocates an extra `8 MiB` and keeps it alive until exit.
3. Opens `cs-observe-<PID>.log` in the OS temporary directory and holds it open while running.
4. Creates a TCP server bound only to `127.0.0.1` on an **OS-assigned ephemeral port**. Replies `OK` or `GROWN` and logs every request received.

`127.0.0.1` is the **loopback** address: connections from the local machine to itself. The exercise does not expose any port on LAN or the Internet. If two demo instances run concurrently, each process receives its own PID and port.

### 2.3. Launching and Recording Three Values

In Terminal A:

~~~bash
python observe_app.py
~~~

If Python is invoked as `python3`, run `python3 observe_app.py`; on Windows you can use `py -3 observe_app.py`.

Sample output, **illustrative numbers only**:

~~~text
PID=23842
PORT=49371
LOG=/tmp/cs-observe-23842.log
Open http://127.0.0.1:PORT/ or /grow (substitute PORT).
Press Ctrl+C in this terminal to stop.
~~~

Replace `<PID>`, `<PORT>`, and `<LOG_PATH>` in the commands below with the **actual values** printed by your application; on Windows the log path usually resides in the user temp directory rather than `/tmp`.

| Item | Record | Used To |
|---|---|---|
| PID | E.g., `23842` | Query the exact process |
| PORT | E.g., `49371` | Find the listening socket and send HTTP requests |
| LOG | E.g., `/tmp/cs-observe-23842.log` | Verify the open file and inspect log contents |

Keep Terminal A running. If you stop and restart it, grab the **new PID, PORT, and LOG**. Never treat `23842` as a fixed PID.

## 3. Observing Processes on Linux

Terminal B uses a shell on Linux. The commands below inspect only the test application's process.

### 3.1. Viewing PID, Parent Process, CPU, and Memory

~~~bash
ps -p <PID> -o pid,ppid,stat,etime,%cpu,%mem,rss,vsz,comm
~~~

Common columns explained:

| Column | Content |
|---|---|
| `PID` | Queried process ID |
| `PPID` | Parent process ID (e.g., the shell that launched Python) |
| `STAT` | Status code; `S` usually indicates sleeping/waiting, `R` indicates running |
| `ELAPSED`/`ETIME` | Elapsed time since process start |
| `%CPU` | CPU percentage per `ps` convention; typically an average over lifetime, not instantaneous |
| `%MEM` | Estimated percentage of physical memory attributed to the process |
| `RSS` | Resident set size; on Linux `ps`, usually reported in **KiB** |
| `VSZ` | Virtual memory size; on Linux `ps`, usually reported in **KiB** |
| `COMMAND`/`COMM` | Command name; may be just `python`, not the script name |

To view Linux memory status fields in a more readable form:

~~~bash
cat /proc/<PID>/status
~~~

In the output, note fields such as `Name`, `State`, `Pid`, `PPid`, `VmSize`, `VmRSS`, and `Threads`. Some fields or calculations vary across kernels; values can change between commands.

For continuous updates if installed:

~~~bash
top -p <PID>
~~~

Press `q` to quit `top` (without stopping the application). `top` samples periodically; `ps` provides only a **point-in-time snapshot**.

### 3.2. Viewing Open Files and Resources

On Linux, `/proc/<PID>/fd` usually contains symlinks from **file descriptor numbers** to open resources:

~~~bash
ls -l /proc/<PID>/fd
~~~

You may see output like:

~~~text
0 -> /dev/pts/0
1 -> /dev/pts/0
2 -> /dev/pts/0
3 -> /tmp/cs-observe-23842.log
4 -> socket:[...]
~~~

Descriptor numbers are **illustrative only**: `0`, `1`, and `2` normally correspond to stdin, stdout, stderr, though they do not always point to a terminal as shown. Descriptor numbers for the log and socket depend on the environment, libraries, and timing.

If `lsof` (List Open Files) is available:

~~~bash
lsof -nP -p <PID>
~~~

In `lsof`, the log file typically appears as type `REG` (regular file), sockets may appear as `IPv4`, and entries like `cwd`, `txt`, and shared libraries may appear. `-nP` skips DNS and service-name lookups for addresses and ports.

**Note:** a file **existing on disk** is not necessarily open by the process; listing open files shows active associations between the process and resources. Permissions on `/proc` or `lsof` may restrict certain details even while the process runs.

### 3.3. Finding the Process's TCP Socket

On Linux systems with `ss`:

~~~bash
ss -ltnp
~~~

Flags: `-l` for listening sockets, `-t` for TCP, `-n` for numeric addresses/ports, `-p` for process information. Look for the row with `127.0.0.1:<PORT>`. On some configurations, `pid=...` is hidden due to permissions.

With `lsof`, combine PID and TCP filtering:

~~~bash
lsof -nP -a -p <PID> -iTCP
~~~

A typical line shows process `python`, protocol TCP, address `127.0.0.1:<PORT>`, and state `LISTEN`. `-a` applies the filters together (logical AND).

Never match solely by port number and assume the owning app: another tool may reflect a different moment, PIDs can change, and sockets can close before a command completes. Cross-check **PID, local address, port, and state**.

## 4. Observing on macOS

macOS shares the concepts of processes, virtual memory, and file descriptors, though standard installations lack Linux-style `/proc/<PID>/fd`. Use the following tools.

### 4.1. Processes and Memory

~~~bash
ps -p <PID> -o pid,ppid,stat,etime,%cpu,rss,vsz,comm
~~~

`rss` and `vsz` are shown by `ps` in KiB on common versions; these numbers are not identical to Activity Monitor metrics. Open **Activity Monitor**, locate the Python process by PID (enabling the PID column if needed), and inspect CPU, Memory, and Threads.

On macOS, **Activity Monitor** presents "Memory" using classifications like Real Memory; avoid comparing its display values directly with `VSZ` without understanding each counter.

### 4.2. Files and TCP Connections

~~~bash
lsof -nP -p <PID>
lsof -nP -a -p <PID> -iTCP
~~~

The first lists open resources; the second focuses on the process's TCP sockets. Locate `cs-observe-<PID>.log` and `127.0.0.1:<PORT>`.

In Activity Monitor, select the process and inspect **Open Files and Ports** if available in your version. GUI tools and `lsof` may display slightly different sets due to sampling time and permissions.

## 5. Observing on Windows

Use **PowerShell** in Terminal B. Commands below assume you substitute the actual `<PID>`.

### 5.1. Viewing Process and Memory

~~~powershell
Get-Process -Id <PID> |
    Select-Object Id, ProcessName, CPU, WorkingSet64,
        PrivateMemorySize64, Handles,
        @{Name="Threads";Expression={$_.Threads.Count}}
~~~

Explanation:

- `Id` is the PID; `ProcessName` is usually `python`.
- `CPU` in `Get-Process` is normally **total cumulative CPU seconds**, not current "% CPU".
- `WorkingSet64` is the working set size in **bytes** at read time.
- `PrivateMemorySize64` is Windows' private committed memory counter; it does not mean all of it is currently in physical RAM.
- `Handles` is the total handle count reported by the tool; it **does not** list individual file names.
- `Threads` is the reported thread count.

To query parent PID and command line via WMI/CIM when permitted:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = <PID>" |
    Select-Object ProcessId, ParentProcessId, CommandLine
~~~

`CommandLine` may contain sensitive paths or arguments in production apps; in this practice use only your own test process. Some fields may be hidden by permission limits.

**Task Manager**: press `Ctrl + Shift + Esc`, open the **Details** tab, locate the printed PID, and observe CPU/Memory; additional columns can be enabled depending on Windows version. **Resource Monitor** (run `resmon`) lets you inspect CPU, memory, disk, and network activity per process. UI labels may vary across versions.

### 5.2. Finding Files and Handles

On Windows, `Get-Process` shows **handle count**, yet there is no simple built-in PowerShell equivalent to `lsof -p PID` listing every open file path of a process.

Use **Resource Monitor → CPU → Associated Handles** to search for `cs-observe-<PID>.log`, or Microsoft Sysinternals **Process Explorer** if available. Specialized tools may require elevated privileges; use only granted permissions and inspect only your test process.

Distinguish a **handle** from a **file path**: the same file can be opened multiple times via separate handles, and handle counts include non-file kernel objects. Not seeing a path in one tool does not prove the program closed the file.

### 5.3. Viewing TCP Ports and Owning Process

~~~powershell
Get-NetTCPConnection -OwningProcess <PID> |
    Select-Object LocalAddress, LocalPort,
        RemoteAddress, RemotePort, State, OwningProcess
~~~

Locate the row with `LocalAddress` `127.0.0.1`, `LocalPort` `<PORT>`, `State` `Listen`, and `OwningProcess` matching your PID.

If `Get-NetTCPConnection` is unavailable in your environment, inspect **Resource Monitor → Network → Listening Ports** or run `netstat -ano -p tcp` and match port and PID manually. Output may vary by permissions, timing, and OS version.

## 6. Before – During – After Observation Practice

These steps apply across all three operating systems using the corresponding tools from Sections 3, 4, or 5.

### Step 1 — Record Baseline Measurements

Once the server is running with no requests sent yet, observe:

- PID and PPID; is the process alive?
- Is CPU busy or mostly idle?
- RSS on Linux/macOS or WorkingSet64 on Windows.
- Open log file `<LOG_PATH>`.
- Socket `127.0.0.1:<PORT>` in `LISTEN` state.

Exact numbers are not needed. What matters is recording a **baseline** with each tool and unit noted.

### Step 2 — Send a Normal Request

In a browser on **the same machine**, open:

~~~text
http://127.0.0.1:<PORT>/
~~~

With `<PORT>` replaced by the actual port, you receive `OK`. The program appends a `REQUEST` line to the log file when a request is successfully received and handled.

Inspect the log contents using your OS command:

Linux/macOS:

~~~bash
cat <LOG_PATH>
~~~

Windows PowerShell:

~~~powershell
Get-Content -LiteralPath "<LOG_PATH>"
~~~

If the path contains spaces, quote it properly for your shell. Log lines verify **what requests the application actually received**, whereas network tables reflect only sockets existing at sampling time.

### Step 3 — Observe Short-Lived Connections

Before sending another request, keep a socket inspection tool ready or re-run `ss`/`lsof`/`Get-NetTCPConnection`. During an HTTP call, an `ESTABLISHED` state may briefly appear and vanish right after the exchange finishes. Depending on OS and timing, you may also see `TIME_WAIT` at one endpoint.

**Missing `ESTABLISHED` does not prove no connection occurred.** The program sends a small response and closes the socket, so the exchange may be shorter than your tool's sampling interval. Use the log and HTTP response to confirm the request was handled.

### Step 4 — Trigger an Intentional Memory Change

In the browser, visit:

~~~text
http://127.0.0.1:<PORT>/grow
~~~

The server replies `GROWN` and allocates an additional **8 MiB** on the **first** `/grow` request. Check RSS or WorkingSet64 again. Because the program retains a reference via `extra_memory`, resident memory is expected to grow, though **measurements need not increase by exactly 8 MiB**.

Subsequent `/grow` calls do **not** allocate another 8 MiB because `extra_memory` is already set. This design keeps memory bounded and easy to explain.

Compare:

\[
\Delta M = M_{\text{after /grow}} - M_{\text{before /grow}}.
\]

To convert bytes to MiB:

\[
M_{\text{MiB}} = \frac{M_{\text{byte}}}{1024^2}.
\]

Since `rss` and `vsz` in `ps` are normally in **KiB**, divide by `1024` to get MiB. Never subtract KiB from bytes directly.

### Step 5 — Stop and Observe the State Change

Return to Terminal A and press **Ctrl+C**. Because the app uses `with` blocks, normal exit closes the file and socket objects.

Re-run the same observation commands:

- Querying by PID normally finds no running process.
- The `LISTEN` socket on `127.0.0.1:<PORT>` is no longer owned by that process.
- The log file **still exists on disk**, even though the handle is closed. This illustrates the difference between *a file existing* and *a file being open*.
- Temporary OS-managed TCP states may linger briefly, which does not mean the Python process is still listening.

Delete **only the exact log file printed by the program** afterward if you want to clean up practice artifacts. Never wipe the entire temp directory or kill unrelated Python processes.

### Personal Observation Log Template

| Observation | Initial | After `/` | After `/grow` | After Stopping |
|---|---|---|---|---|
| Process PID exists | Yes | Yes | Yes | Usually no |
| Resident memory / working set | Baseline | Little or no change | May increase noticeably | No process metric |
| Log file open | Yes | Yes | Yes | Closed |
| Log file contents | `START` line | Includes `REQUEST` | Additional `REQUEST` | Written lines remain persisted |
| TCP `LISTEN` on demo port | Yes | Yes | Yes | Gone |
| TCP `ESTABLISHED` | Usually no | Possibly fleeting | Possibly fleeting | No active app connections |

This table states **expectations**, not measurements from your machine. Actual numbers vary with OS, background apps, sampling times, and resource management policies.

## 7. Interpreting Metrics Properly: Snapshots vs. Time Series

### 7.1. A Single Measurement Does Not Prove Root Cause

Suppose RSS rises from `26 MiB` to `34 MiB` after `/grow`. That evidence is consistent with the extra allocation, yet looking at two numbers without knowing what the program did cannot justify calling it a "memory leak".

A **memory leak** generally refers to memory retained or unfreed when no longer needed, causing resource consumption to grow or fail to return to expected baselines over the application's lifecycle. Here, `extra_memory` is **intentionally retained**, so a one-time jump is expected behavior. Continuous upward drift across thousands of requests warrants a different investigation.

Likewise, low CPU while the server blocks in `accept()` is normal; the call is waiting on network activity, not hung or dead.

### 7.2. Counters Differ Across Platforms

| Fact to Verify | Observation Source | Common Sources of Misinterpretation |
|---|---|---|
| Is the process still running? | PID, start time, state, logs | PIDs can be reused after process exit |
| Is the program using heavy CPU? | `top`/Task Manager, time-window graphs | Cumulative CPU time vs. CPU %; logical CPU count affects % scaling |
| Is memory growing? | RSS or WorkingSet64 time series | Allocations, page reclamation, shared pages, and caches cause fluctuation |
| Is the right log file open? | `lsof`, `/proc/PID/fd`, Resource Monitor | Paths may differ, permissions required; file on disk does not imply open |
| Is the app awaiting connections? | `ss`, `lsof`, `Get-NetTCPConnection` | Distinguish `LISTEN` from `ESTABLISHED` and verify matching PID |
| Did an HTTP request finish? | Client response, application logs | Seeing a socket does not guarantee the app completed processing |

### 7.3. Processes, Threads, and I/O Operations

A running process does **not occupy the CPU continuously**. In the server loop:

~~~text
CPU prepares work
    |
    v
accept() --waiting for network request--> accepts connection
    |
    v
recv()   --waiting for data-------------> reads request
    |
    v
writes log / sends response
    |
    v
loops back to accept()
~~~

While waiting on I/O, the thread enters a sleeping/waiting state under the scheduler. Thus a process in state `S` on Linux or near 0 CPU on Windows can be operating **exactly as designed**.

Conversely, a **multithreaded** application can use multiple logical CPUs. Different tools normalize CPU % differently; always check tool documentation and aggregation conventions when comparing numbers.

## 8. Troubleshooting Scenarios Using Minimum Evidence

### 8.1. Application Fails to Start with "Address already in use"

Suppose a service wants to bind fixed port `8080` and fails with an address-conflict error.

**Investigation steps:**

1. Check the exact bind address: `127.0.0.1:8080` vs. `0.0.0.0:8080`, and TCP vs. UDP.
2. Run `ss`, `lsof`, or `Get-NetTCPConnection` to find the `LISTEN` socket on that port.
3. Cross-check the PID and process name; verify whether it is a process you manage.
4. If it is a legitimate service, choose another port or adjust configuration. Do not blindly kill an unknown process merely because it holds the port.

A port in `TIME_WAIT` **differs from a `LISTEN` socket**. Depending on OS and socket options, the effect on `bind` differs. Always inspect first before deciding how to resolve.

### 8.2. Application Is "Slow" While CPU Is Low

Possible causes include disk I/O waits, network latency, lock contention, slow downstream services, or slow database queries. Low CPU merely indicates the process was not compute-bound during most of the interval; it **does not** identify what it was waiting on.

Combine:

- Process and thread states.
- Request latencies in logs.
- File/disk activity or socket and connection states.
- Downstream service latency if appropriate telemetry exists.

Distributed systems need synchronized timestamps, request IDs, and per-step timings. Having an active TCP connection does not prove the remote service finished handling the request.

### 8.3. Memory Usage Steadily Climbs

Track across **multiple timestamps** in consistent units:

| Time | Example RSS |
|---|---:|
| 0 min | 45 MiB |
| 5 min | 52 MiB |
| 10 min | 66 MiB |
| 15 min | 80 MiB |

If growth persists, investigate caches, large inputs, retained references, or resource leaks. Rising RSS is a **signal**, not a diagnosis. A profiler or heap snapshot may be needed alongside comparing workload volume over time.

## 9. Designing Explainable Measurements

A simple experimental method:

1. **State a hypothesis.** E.g., "Calling `/grow` the first time increases the process's resident memory."
2. **Identify control variables.** Keep the same PID, application, tool, and unit over a short test window.
3. **Take a baseline.** Record PID, timestamp, counter values, and load conditions.
4. **Apply one change.** Call `/grow` exactly once.
5. **Remeasure the same way.** Compare values over a few sampling ticks if needed.
6. **Corroborate across sources.** Confirm HTTP returned `GROWN`, the log recorded the request, and memory shifted accordingly.
7. **State limitations.** Do not claim exact byte equality given allocation vs. physical memory differences; do not label a one-time allocation a memory leak.

This connects to **algorithms and complexity**: theory predicts resource growth with input size, while measurement verifies how a concrete program behaves in practice. For example, an `O(n)` structure typically uses `O(n)` space for primary data, while actual RSS also reflects runtime overhead, allocator strategy, and memory layout.

Good measurements are **reproducible**, record context, state units explicitly, and separate raw observations from causal interpretation.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`observe_app.py` is a process." | The file is a program; each run spawns a process instance with its own PID |
| "0% CPU means the app is dead." | The app may simply be waiting on network or disk I/O |
| "2 GiB VSZ means the app uses 2 GiB RAM." | VSZ reflects virtual address space, unlike RSS/working set |
| "Windows PrivateMemorySize64 and Linux RSS are the same metric." | They measure different concepts; check exact definitions and units |
| "The log file still exists so the app still holds it open." | Files on disk persist after handles are closed |
| "One TCP port equals one connection." | One listening socket and many connections can share a local port with distinct remote endpoints |
| "Didn't see `ESTABLISHED`, so no request happened." | The connection may have completed faster than the sampling interval |
| "TCP `LISTEN` means anyone on the Internet can connect." | Bind address, firewall, and network config govern reachability; `127.0.0.1` accepts loopback only |
| "Recording the PID identifies the exact process forever." | PIDs can be recycled; record start time for long-term tracking |
| "Memory grew after `/grow`, so there is a memory leak." | In this example it is an intentional retained allocation |
| "Tool didn't show the file/socket, so none exists." | May be due to permissions, tool scope, filters, or timing |

## 11. Permissions, Privacy, and Safe Practice

OS observation tools can expose **private directory paths, usernames, CLI arguments, hostnames, network addresses**, and sometimes sensitive data. In study or work settings:

- Inspect only processes, files, and ports you own or are authorized to examine.
- Avoid sharing raw `CommandLine`, logs, or screenshots containing tokens, passwords, customer data, or PII.
- Never elevate privileges just to bypass access boundaries on shared machines; test tools on your own processes first.
- When using monitoring flags that capture network payloads or memory dumps, understand what data is collected. This lesson **requires none** of those operations.
- Keep the demo server bound to `127.0.0.1`; do not change it to `0.0.0.0` to expose it across the network without proper justification and controls.
- Never terminate system processes, production services, or delete another program's files to complete an exercise.

This lesson is scoped to OS-level resource observation. Complex application bugs require **application logs, metrics, tracing, profilers, and test suites** to link OS metrics back to specific functions, requests, or transactions.

## 12. Self-Check Exercises

**Exercise 1 — Distinguishing Program and Process.** Launch `observe_app.py` twice in two separate terminals. Record PID, PORT, and LOG for each run. Why do the two outputs differ when the filename is the same?

*Hint:* Each executing instance receives its own resources and identifiers. Port `0` asks the OS to pick an available port per socket.

**Exercise 2 — Memory Growth Signals.** Measure RSS/working set before and after calling `/grow`. Call `/grow` a second time and measure again. Why can the first call rise while the second shows little or no further growth?

*Hint:* `extra_memory` is allocated only once; measurements also fluctuate with OS allocation policies.

**Exercise 3 — Open File vs. Existing File.** Note the log filename while running, stop the app, then inspect the file again. Explain why its contents remain even though the process is gone.

*Hint:* Closing a descriptor/handle does not unlink the file from the filesystem.

**Exercise 4 — Short-Lived Network Connections.** Run socket inspection commands several times while calling `/`. If you see only `LISTEN` and never `ESTABLISHED`, can you conclude the request failed?

*Hint:* Cross-check HTTP response and log entries against sampling timing. Connections can close very rapidly.

**Exercise 5 — Operational Triage Scenario.** An HTTP service still has a PID, ~0% CPU, and a `LISTEN` socket, yet browsers time out waiting. List at least three follow-up observations and the hypothesis each one tests.

*Hint:* Check connection counts, request latency logs, thread/I/O wait states, downstream connections, and resource limits. `LISTEN` alone does not prove requests are finishing.

### Personal Observation Table

| Attribute | Measured Value | Timestamp / Tool | Notes |
|---|---|---|---|
| PID, PPID, uptime | … | … | … |
| CPU, state | … | … | … |
| RSS / working set before `/grow` | … | … | … |
| RSS / working set after `/grow` | … | … | … |
| Open log file | … | … | … |
| TCP `LISTEN` and port | … | … | … |
| Log line after HTTP | … | … | … |
| State after Ctrl+C | … | … | … |

## 13. Connecting to Foundational Computer Science Concepts

| CS Concept | What Was Observed in Practice |
|---|---|
| **Information representation** | CPU, RSS, VSZ, bytes, KiB, MiB are measurements requiring explicit unit interpretation |
| **Operating systems** | PID, PPID, threads, virtual memory, descriptors/handles, scheduling, and I/O wait states |
| **Data structures** | `bytearray` occupies memory; memory regions are allocated and addressed |
| **Algorithms & complexity** | Memory grows with allocated data; `O(n)` theory checked against real measurements |
| **Filesystems** | Filenames, paths, file contents, and descriptors/handles are related yet distinct |
| **Computer networks** | TCP, loopback address, ports, `LISTEN` sockets, short-lived connections, and HTTP |
| **Databases & services** | Logs, metrics, and requests form evidence for analyzing system behavior |
| **Computational thinking** | Formulating hypotheses, isolating variables, measuring before/after, and stating bounded conclusions |

**Conclusion:** Observing an application bridges **source code** and the **actual resources** allocated by the operating system. PID identifies the running instance; CPU and memory counters reflect resource usage; files and handles reveal open resources; addresses, ports, and socket states show how the app participates in networking. By measuring the right process, at the right time, in consistent units, and corroborating across multiple sources, you turn a vague hunch that "something is wrong" into a concrete, testable engineering hypothesis.
