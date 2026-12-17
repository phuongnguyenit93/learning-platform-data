# File Descriptors, Process Limits, and Resource Lifecycle

On Unix-like operating systems, an application accesses a socket through a **file descriptor (FD)**: a small integer representing a reference to a kernel-managed resource. A socket descriptor points to socket state in the kernel, including socket type, address/port, send/receive queues, and protocol state. Each process has its own descriptor table, so two processes can both hold descriptor number `5` without necessarily referencing the same resource.

A process can open thousands of connections yet still be constrained by the number of descriptors it is allowed to hold. Upon hitting the limit, operations such as `socket()`, `accept()`, or `open()` can fail. If a program fails to close sockets promptly, descriptors leak and available new connection capacity can dwindle until the service can no longer accept clients.

To operate TCP/UDP reliably, you need to understand how descriptors differ from kernel socket objects, how `accept()` allocates new resources, how `dup()`/`fork()` share references, how `close()` differs from `shutdown()`, and how per-process limits differ from system-wide limits.

After this lesson, you will be able to:

- Explain file descriptors, descriptor tables, open file descriptions, and kernel socket objects.
- Distinguish listening sockets from connected sockets returned by `accept()`.
- Describe the impact of `dup()`, `fork()`, and close-on-exec on socket lifecycles.
- Explain `RLIMIT_NOFILE`, `EMFILE`, and `ENFILE` errors on Linux.
- Distinguish descriptor exhaustion from ephemeral port, backlog, or socket memory exhaustion.
- Analyze `close()`, `shutdown()`, and the TCP `TIME_WAIT` state.
- Use `/proc`, `lsof`, `ss`, `ulimit`, PowerShell, and Python to find leaked sockets/descriptors.
- Write socket code with clear resource lifecycles and handle out-of-descriptor errors.

## 1. What Is a File Descriptor?

In Unix/Linux, a file descriptor is a non-negative integer used by a process as an index to access an I/O resource. A descriptor can represent a regular file, directory, pipe, terminal, socket, or another resource type for which the kernel provides a descriptor interface.

When a program calls `socket()`, the kernel creates a socket and returns a descriptor, such as `3`. The program passes this integer into calls like `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()`, and `close()`.

```text
Server process
+--------------------------------+
| Descriptor table               |
|                                |
| 0  -> stdin                    |
| 1  -> stdout                   |
| 2  -> stderr                   |
| 3  -> listening socket         |
| 4  -> connected socket: client A|
| 5  -> connected socket: client B|
+--------------------------------+
               |
               v
       Kernel manages socket,
       TCP state, buffers, and queues
```

Numbers `0`, `1`, and `2` are conventionally standard input, standard output, and standard error. This is a widespread convention, not a descriptor limit. As a process opens and closes resources, FD numbers get reused; never treat an FD as a permanent identifier for a connection.

### Descriptors Have Meaning Only Within a Process

Suppose process A holds a socket at FD `7`. Process B can also have FD `7`, yet this number is only an index in each process's own table. Process A's FD `7` might be a TCP socket, while process B's FD `7` might be a log file.

When logging or diagnosing issues, always pair an FD with its PID and observation timestamp. Logging only "socket 7 is stuck" without a PID causes confusion.

## 2. Descriptor Table, Open File Description, and Socket Object

To understand descriptor duplication and socket closing, distinguish three conceptual layers:

1. **Descriptor table entry:** an entry in one process's table holding the FD number and descriptor flags such as close-on-exec.
2. **Open file description / file object:** a kernel object referenced by one or more descriptors. On Unix, descriptors created by `dup()` or inherited across `fork()` can reference the same open file description.
3. **Socket object and protocol state:** socket state in the kernel, containing addresses/ports, TCP state, buffers, and queues. The socket's open file description holds a reference to this socket.

Conceptual model:

```text
Process A descriptor table       Kernel
+------------------------+       +-----------------------+
| FD 4 ------------------|------>| open file description |
| FD 8 ------------------|---+   |       socket ref      |
+------------------------+   |   +-----------+-----------+
                             |               |
Process B descriptor table   |               v
+------------------------+   |   +-----------------------+
| FD 6 ------------------|---+-->| socket object         |
+------------------------+       | TCP/UDP state, buffers|
                                 +-----------------------+
```

This is a simplified view suited to understanding lifecycles. Specific internal structures vary across operating systems; Windows uses its own `SOCKET`/handle model, so Unix open file description terminology should not be applied verbatim to Windows.

### Why Does Distinguishing These Layers Matter?

If multiple descriptors reference the same socket, closing one descriptor will not necessarily make the socket disappear. The kernel frees resources only when all associated references are closed and protocol state allows cleanup. Conversely, if an application forgets to close a descriptor in a child process, the socket can remain alive even after the parent process calls `close()`.

## 3. Listening Sockets and Connected Sockets

A TCP server typically creates one socket to listen for connections. After calling `bind()` and `listen()`, this socket enters the listening state. When a client connects, the server calls `accept()`, which returns **a new socket** representing that specific connection.

The listening socket continues listening for other clients. The socket returned by `accept()` has its own connection state and is used to exchange data with one client.

```text
Server
  socket() -> FD 3
  bind()
  listen()
       |
       +---------------- Listening FD 3 ----------------+
       |                                                |
    accept()                                         accept()
       |                                                |
       v                                                v
  Connected FD 4                                  Connected FD 5
  peer A                                           peer B
       |                                                |
    recv/send                                         recv/send
```

A server has one listening FD and many connected FDs. If a server serves 5,000 concurrent TCP clients, it generally needs at least around 5,001 socket descriptors for the listener and connections, plus descriptors for logs, files, pipes, event loops, and other resources. Actual FD usage may be higher depending on architecture.

With UDP, sockets usually do not use `listen()`/`accept()`. A single UDP socket can send/receive datagrams from many peers using `sendto()`/`recvfrom()`, or be `connect()`ed at the API level to fix a default peer without a TCP handshake.

## 4. `accept()` Allocates a New Resource

`accept()` takes a connection that has completed setup from the accept-pending queue and creates a new socket descriptor for that connection. The listener remains alive.

Python example:

```python
import socket

HOST = "127.0.0.1"
PORT = 50000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(128)

    while True:
        conn, peer = listener.accept()
        print("accepted", peer)

        # conn is a separate socket for this client.
        # Listener continues accepting other connections.
        with conn:
            data = conn.recv(4096)
            if data:
                conn.sendall(data)
```

In this example, `listener` holds the listening socket resource. On each successful `accept()`, `conn` is a separate socket. The `with conn:` block closes the client socket upon exiting the block, even if data processing raises an exception. The `with listener:` block closes the listener when the server stops or exits the loop.

In a concurrent server, each accepted socket is usually handed off to a worker thread, process, or event loop. Ownership must be unambiguous so it is clear which component closes the socket. If both sides assume the other will close it, descriptors easily leak.

## 5. `dup()` and Multiple Descriptors Referencing One Socket

On Unix, `dup(fd)` creates a new descriptor referencing the same open file description as the original FD. Both descriptors access the same socket resource.

```text
FD 4 ----+
         +----> same socket in kernel
FD 9 ----+
```

Closing FD 4 does not automatically close the socket if FD 9 stays open. The socket is released when the final reference is closed and the kernel completes any required cleanup.

This can cause subtle bugs: code calls `close(4)` assuming the connection closed, yet another library or module still holds FD 9. The peer may not see a FIN because a socket reference remains open.

Related calls include `dup()`, `dup2()`, and `dup3()` on supported systems. Document descriptor ownership explicitly after duplication and ensure every copy is closed properly.

## 6. `fork()`, Child Processes, and Inherited Descriptors

On Unix, after `fork()`, the child process receives descriptors corresponding to the parent process's descriptors. These descriptors reference the same open file descriptions/sockets in the kernel. Consequently, a socket can stay open in the child process even after the parent closes its copy.

Model example:

```text
Before fork:
Parent FD 5 ----> socket S

After fork:
Parent FD 5 ----+
                +----> socket S
Child  FD 5 ----+

Parent close(5): socket S is still referenced by Child.
Child close(5):  final reference closed; kernel proceeds to clean up socket.
```

In a prefork server model, multiple workers may inherit the listening socket. There must be an explicit strategy for distributing accepts and closing unneeded descriptors in each process. If workers retain unused listeners or connected sockets, FD counts and kernel resource usage can climb.

### Close-on-exec

If a process calls `exec()` to run another program, descriptors not marked close-on-exec can persist into the new program. This is occasionally done intentionally to pass sockets or pipes to child processes, but can also cause unintended resource leaks.

On Unix, `FD_CLOEXEC` or socket creation flags like `SOCK_CLOEXEC` automatically close descriptors upon a successful `exec()`. Modern Python creates most descriptors as non-inheritable across exec by default, though `fork()` still has its own inheritance semantics. When writing multiprocess code, verify behavior on the exact runtime version in use.

## 7. Per-Process Descriptor Limits

On Linux, the number of descriptors a process can open is governed by the `RLIMIT_NOFILE` resource limit.

A resource limit has two values:

- **Soft limit:** the current threshold enforced on the process.
- **Hard limit:** the upper bound that an unprivileged process generally cannot raise itself past.

The shell command `ulimit -n` shows the shell's soft limit, which is typically inherited by child processes launched from it. For a running service, the limit must be checked on the process itself, because systemd, container runtimes, supervisors, or service managers often set limits different from an interactive terminal.

Examples:

```bash
ulimit -n
ulimit -Sn
ulimit -Hn
```

To inspect the limits of a running process:

```bash
cat /proc/<PID>/limits
```

Look for the `Max open files` line. The soft/hard columns indicate the maximum descriptor limits for that process.

### `RLIMIT_NOFILE` Does Not Count Only Sockets

The limit applies to process descriptors overall, not just TCP connections. Log files, configuration files, pipes, eventfds, epoll descriptors, UDP sockets, and TCP sockets all consume FDs. A server with 2,000 clients that also opens thousands of files or pipes can still hit the limit.

In Unix, the limit is typically interpreted as one plus the highest allocatable FD number; it does not guarantee every number from 0 to the limit is currently in use. Descriptors can be sparse and reused.

## 8. `EMFILE` and `ENFILE`: Descriptor Exhaustion at Two Different Scopes

Two common Linux/Unix errors:

| Error | Meaning | Scope |
|---|---|---|
| `EMFILE` | Too many open files | The process has reached its own descriptor limit |
| `ENFILE` | File table overflow | System-wide file descriptor resources are exhausted or reached the system limit |

`socket()` or `accept()` can fail with `EMFILE` if the process reaches `RLIMIT_NOFILE`. When the system runs out of global file handles, operations can fail with `ENFILE`.

On Linux, diagnostic commands include:

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
sysctl fs.file-max
```

`file-nr` reports allocated file handles, unused handles still tracked per kernel format, and the maximum limit. `file-max` is the system-wide file handle limit. Do not raise these values blindly; inspect memory, resource types, and the cause of rising FDs first.

### Server Symptoms

When `accept()` returns `EMFILE`, the listener still exists, but the process cannot admit new connections onto new descriptors. Incoming connections may sit in the backlog, time out, or be rejected depending on state and OS. If the application does not log accept errors, the issue can be mistaken for flaky networking.

## 9. Descriptor Exhaustion Differs from Port and Backlog Exhaustion

Not every failure to accept connections is caused by file descriptors. A server has multiple independent limits:

| Resource | What is limited? | Signals to check |
|---|---|---|
| Process FD limit | Descriptors a process can hold | `EMFILE`, FD count near `RLIMIT_NOFILE` |
| System file table | System-wide file/socket handles | `ENFILE`, `/proc/sys/fs/file-nr` |
| Listen backlog | Connections waiting for `accept()` or setup queues depending on OS | Listener queue growing, slow accept, SYN/accept queue overflow |
| Ephemeral port range | Temporary source ports for outbound connections | Port allocation errors, many closing connections, narrow port range |
| Socket memory/buffers | Kernel memory for sockets and packets | `ENOBUFS`, drops, growing receive/send queues |
| CPU/worker capacity | Capacity to process connections and data | High CPU, slow event loop, growing worker queues |

One FD per socket does not mean each socket consumes a unique local port in a non-reusable way. Multiple TCP connections are distinguished by the 4/5-tuple of source address/port, destination address/port, and protocol. Ephemeral port exhaustion is a different issue from `RLIMIT_NOFILE`.

`TIME_WAIT` also does not mean an FD is still open. The kernel can retain TCP TIME_WAIT state after the application has already closed the socket descriptor. Therefore, counting `TIME_WAIT` via `ss` or `netstat` is not the same as counting a process's FDs.

## 10. How Do `close()` and `shutdown()` Differ?

The two calls serve different goals:

- **`shutdown()`** alters a socket's communication directions. The application can stop sending while continuing to receive, or stop both directions.
- **`close()`** closes the process's descriptor. If it is the last reference to the socket, the kernel starts socket teardown per protocol state and configuration.

`shutdown()` modes on Unix:

| Value | Meaning |
|---|---|
| `SHUT_RD` | Stop receiving additional data via the socket in the application |
| `SHUT_WR` | Stop sending additional data; TCP performs a half-close on the sending direction |
| `SHUT_RDWR` | Shut down both reading and writing directions |

Half-close example:

```python
import socket

sock = socket.create_connection(("127.0.0.1", 50000))
sock.sendall(b"request body")
sock.shutdown(socket.SHUT_WR)

# Can still receive peer response after half-closing the write direction.
response = bytearray()
while True:
    chunk = sock.recv(4096)
    if not chunk:
        break
    response.extend(chunk)

sock.close()
```

Here, `shutdown(SHUT_WR)` signals that the client finished sending data and will send no more bytes. The client continues reading the response. After reading EOF, `close()` frees the descriptor.

`close()` does not always mean the peer immediately receives a FIN at the exact instant of the call. The kernel may still have pending outgoing data, the socket may be shared by other descriptors, and linger options can affect teardown behavior. For applications needing explicit termination semantics, define protocol-level completion messages or appropriate half-close rather than relying on packet timing assumptions.

## 11. TCP Socket Lifecycle

A TCP client typically passes through these stages:

```text
socket()
   |
   v
connect() ---- error ----> close()
   |
   v
ESTABLISHED
   |
   +---- send()/recv() ----+
   |                       |
   +-----------------------+
   |
shutdown() as needed
   |
close()
   |
   v
Kernel completes TCP close;
TIME_WAIT may exist on one endpoint
```

Server:

```text
socket() -> bind() -> listen()
                         |
                         v
                      accept()
                         |
                         v
                 connected socket
                         |
                    send()/recv()
                         |
                   shutdown()/close()

Listening socket continues accepting other clients
until the listener itself is closed.
```

UDP sockets have a shorter API lifecycle because there is no TCP handshake or FIN/TIME_WAIT states. Applications still must close descriptors when done; a UDP socket can bind, send/receive datagrams, optionally connect at the API level, and then close.

## 12. `TIME_WAIT` Is Not a Leaked Socket Descriptor

When an endpoint performs a TCP active close, it commonly passes through TIME_WAIT after the FIN/ACK exchange completes. The kernel holds this state briefly to handle old segments lingering on the network and ensure the final ACK for FIN can be retransmitted if needed.

After the application calls `close()` and the final descriptor is freed, a TIME_WAIT entry can still appear in the kernel's TCP state table. That does not mean the process still holds an open FD.

Distinguish:

- **FD leak:** the process keeps holding descriptors referencing sockets/files; the process FD count grows or fails to drop.
- **TIME_WAIT:** TCP state maintained by the kernel after the application already closed the descriptor; usually no FD remains in the process.
- **CLOSE_WAIT:** the peer sent FIN and local TCP received it, yet the local application has not closed the socket; prolonged CLOSE_WAIT often indicates the application forgot to call close.

If you see many TIME_WAIT entries, inspect client/server roles, short-lived connection creation rates, NAT, and connection reuse design. If you see many CLOSE_WAIT entries, check whether the code closes sockets after the peer ends. If process FD count rises continuously, investigate leaks rather than attributing every TCP state to one cause.

## 13. Closing Sockets in Code: Ownership and Cleanup

The practical rule is to establish clear socket ownership and guarantee that both normal paths and exception paths release resources.

### Python: Using Context Managers

```python
import socket

def fetch_once(host: str, port: int) -> bytes:
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.sendall(b"hello\n")
        return sock.recv(4096)
```

Upon leaving the `with` block, Python calls `close()` on the socket, even if code inside the block raises an exception. Timeouts keep connect/read operations from hanging forever, though the application still must decide how to handle timeouts and incomplete data.

### Python Server: Each Connection Has an Owner

```python
import socket

def serve_client(conn: socket.socket) -> None:
    with conn:
        while True:
            data = conn.recv(4096)
            if not data:
                return
            conn.sendall(data)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 50000))
    listener.listen(128)

    while True:
        conn, peer = listener.accept()
        # In a real server, hand conn to a worker with clear ownership.
        serve_client(conn)
```

This example processes sequentially to illustrate ownership. Production servers may use threads, processes, or event loops; regardless of the model, guarantee each socket is closed exactly once by its owner and not retained accidentally.

### Common Ownership Bugs

- Creating sockets in a loop without calling `close()` on error.
- Workers exiting without closing accepted sockets.
- Storing sockets in a global collection and forgetting to remove them on peer disconnect.
- Passing a socket to a thread/process where neither sender nor receiver knows who is responsible for closing it.
- Calling `dup()` or `fork()` and closing only one copy of the descriptor.
- Keeping listeners or accepted sockets in a cache after the service no longer needs them.
- Letting exceptions escape code before cleanup when not using context managers/`finally`.

## 14. Observing Descriptors on Linux

### Counting a Process's FDs

```bash
ls -1 /proc/<PID>/fd | wc -l
```

This command counts descriptors held by the process at the moment of observation. The count can change immediately as the process opens/closes resources.

### Checking What Descriptors Point To

```bash
ls -l /proc/<PID>/fd
```

Symlinks can show file paths, `socket:[inode]`, `pipe:[inode]`, or other resource types. Socket inodes can be matched against socket diagnostic tools.

### Using `lsof`

```bash
lsof -nP -p <PID>
lsof -nP -p <PID> -a -i
```

`lsof` lists files/sockets held by the process. Depending on permissions and version, some details may be hidden without sufficient privileges to inspect other processes.

### Inspecting TCP/UDP Connections

```bash
ss -tanp
ss -uanp
ss -s
```

- `-t`: TCP.
- `-u`: UDP.
- `-a`: all matching sockets, including listening.
- `-n`: do not resolve names.
- `-p`: display process info if permitted.

`ss` shows kernel socket state; it does not replace counting FDs inside a process. A socket in TIME_WAIT may no longer have an application descriptor.

### Checking Limits and System Errors

```bash
cat /proc/<PID>/limits
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
```

Compare the PID's FD count against the `Max open files` soft limit. If FD count climbs steadily over time and fails to drop after clients disconnect, identify which descriptor type is growing and where in code it is created.

## 15. Observing on Windows

Windows Winsock uses the `SOCKET` type for socket descriptors. `SOCKET` is an opaque value managed by Winsock and should not be assumed equivalent to a Unix file descriptor or closable with `CloseHandle()`. Winsock sockets must be closed via `closesocket()`; in Python, `socket.close()` invokes the appropriate cleanup.

PowerShell tools:

```powershell
Get-Process -Id <PID> | Select-Object Id, ProcessName, HandleCount
Get-NetTCPConnection -OwningProcess <PID>
netstat -ano
```

`HandleCount` is the total handle count of the process, not socket count alone. `Get-NetTCPConnection` and `netstat -ano` help inspect TCP connections with owning PIDs when available. Sysinternals TCPView or Process Explorer can assist with inspecting sockets/handles graphically.

Winsock has its own errors such as `WSAEMFILE` (too many sockets/descriptors in Winsock context) or `WSAENOBUFS` (insufficient buffer/resources). Do not interpret every Winsock error identically to Linux `EMFILE`; check platform error codes and API documentation.

## 16. Tracking Leaks Over Time

A single snapshot of FD count only shows the count at one instant. To detect leaks, track the trend:

1. Record the PID, timestamp, and initial FD count.
2. Create a controlled batch of test connections.
3. Close the clients and wait for the application to complete cleanup.
4. Count FDs again; the count should return to baseline or fluctuate within a stable band.
5. Repeat across several rounds. If FD count grows nearly linearly with rounds, a leak may exist.
6. Diff `/proc/<PID>/fd` or `lsof` listings before/after to see which resource type is growing.
7. Use stack traces, accept/close logging, or tracing to locate the code path failing to clean up.

For example, if each disconnected client leaves one extra `socket:[inode]` in the process, look for workers exiting without closing accepted sockets or collections retaining references. If FD count stays flat while `TIME_WAIT` grows, the issue may be connection churn rather than an FD leak.

## 17. Capacity Planning for High-Concurrency Servers

Before raising FD limits, estimate the required descriptor count:

\[
FD_{needed} \approx N_{connections} + FD_{listeners} + FD_{logs} + FD_{files} + FD_{pipes} + FD_{runtime}
\]

This is a rough estimate. Each TCP connection typically requires one socket FD; a UDP socket can be shared across many peers; an event loop may use additional epoll/kqueue descriptors; libraries and runtimes also open files/pipes.

Example of a server targeting 8,000 concurrent clients:

| Resource group | Estimate |
|---|---:|
| Accepted TCP sockets | 8,000 |
| Listening sockets | 20 |
| Log/config/data files | 80 |
| Pipes/event descriptors | 120 |
| Runtime and operational headroom | 780 |
| Illustrative total target | 9,000 |

These numbers only illustrate budget addition, not a default configuration. Measure actual FDs under target load, account for headroom during deploys/log rotation/diagnostics, and set limits via the service manager/container appropriately.

If raising `RLIMIT_NOFILE`, also evaluate memory for socket buffers, CPU, worker capacity, listen backlog, ephemeral port range, and other kernel limits. Raising FD limits alone will not let an application handle more connections if the event loop or memory is already the bottleneck.

## 18. Diagnosing `Too many open files` Errors

When a server fails to open sockets or `accept()` fails, follow this sequence:

1. **Record the exact error:** distinguish `EMFILE`, `ENFILE`, `ENOBUFS`, or the corresponding Winsock error.
2. **Identify the PID:** verify you are inspecting the right process and the right instance/container.
3. **Read soft/hard limits:** inspect `/proc/<PID>/limits` or service manager config; do not check only `ulimit` in a separate terminal.
4. **Count current FDs:** check `/proc/<PID>/fd`, `lsof`, or the appropriate Windows tool.
5. **Classify descriptors:** are sockets, log files, pipes, event descriptors, or other files increasing?
6. **Separate leaks from real load:** do FDs grow with active clients or keep rising after clients close?
7. **Check socket states:** use `ss`/`netstat` to distinguish ESTABLISHED, CLOSE_WAIT, TIME_WAIT, and listener queues.
8. **Check system-wide state:** if `ENFILE`, inspect the global file table and other processes; if `EMFILE`, focus on process limits/ownership.
9. **Audit cleanup code:** check exception, timeout, disconnect, cancellation, and worker shutdown branches.
10. **Adjust based on measurements:** fix leaks first; then set appropriate limits/capacity and monitor again under load.

Do not raise limits endlessly to hide a leak. A process can keep consuming kernel memory and impact the entire host if resources go unmanaged.

## 19. Lab Exercises

1. **Observe FDs:** run a simple TCP server, inspect the process's FDs before and after clients connect. Identify the listener and accepted sockets.
2. **Verify cleanup:** connect and disconnect multiple clients. Track FD counts before/after; confirm the descriptor count returns to baseline.
3. **Reproduce a leak in a lab:** build a server version that intentionally keeps accepted sockets in a collection after clients close. Watch the FD count climb; then fix ownership and cleanup.
4. **Experiment with `dup()`:** on Unix, duplicate a socket descriptor, close the original, and verify the socket still works via the copy. Close the final copy and observe the peer seeing teardown.
5. **Experiment with inheritance via `fork()`:** in a Unix lab, create a socket before forking. Close the descriptor in the parent while keeping it in the child; observe that the socket is not released until the child closes its copy.
6. **Inspect limits:** check `ulimit -n`, `/proc/<PID>/limits`, and `file-nr`. Compare the shell's soft/hard limits with a running service process.
7. **Distinguish TIME_WAIT and FDs:** close a TCP connection, inspect `ss -tan` and the process's FD count. Confirm TIME_WAIT can persist after the FD is gone.
8. **Windows diagnostics:** use `Get-Process`, `Get-NetTCPConnection`, and `netstat -ano` to compare handle counts with TCP connection counts for a lab process.

Only run multi-socket experiments on machines/labs you control. Keep client counts low, set timeouts, and clean up processes afterward; never intentionally exhaust descriptors on production machines or services.

## 20. Common Misconceptions

- **"An FD is the socket object itself."** Not quite. An FD is a reference in the process's table; the kernel manages the underlying socket object and protocol state.
- **"FD number 7 is always the same socket."** False. FDs only have meaning within a process and can be reused after closing.
- **"`accept()` returns the listening socket."** False. It creates/returns a new socket for the specific connection; the listener continues waiting for other clients.
- **"Closing one `dup()` copy always closes the socket."** False. Other descriptors may still reference the same resource.
- **"Parent close after `fork()` closes the child's socket too."** False. The child holds an inherited descriptor and must close its own copy.
- **"`close()` and `shutdown()` are identical."** False. `shutdown()` disables reading/writing directions; `close()` releases the process's descriptor.
- **"TIME_WAIT proves an FD leaked."** False. TIME_WAIT is kernel TCP state and commonly remains after the application closed the descriptor.
- **"CLOSE_WAIT is the same as TIME_WAIT."** False. CLOSE_WAIT usually means the peer sent FIN while the local application has not closed the socket yet.
- **"EMFILE and ENFILE share the same limit."** False. EMFILE is a per-process limit; ENFILE is the system-wide file table resource.
- **"Raising `ulimit -n` in a terminal always fixes the service limit."** False. Service managers/containers may set separate limits; inspect the running process.
- **"HandleCount on Windows is the socket count."** False. It is the total generic handle count of the process; use socket-specific tools to inspect connections.
- **"Many TIME_WAIT sockets mean FD limit must be raised."** False. TIME_WAIT is not an open descriptor; investigate connection churn, endpoint roles, and port ranges.

## 21. Mastery Check

Before moving to the next socket model topic, answer these yourself:

- [ ] What is a file descriptor, and why does an FD have meaning only within a single process?
- [ ] How does a descriptor table entry differ from an open file description/socket object?
- [ ] Why does `accept()` create a new socket while the listener stays open?
- [ ] How do `dup()` and `fork()` affect socket reference counts?
- [ ] What risk does close-on-exec mitigate?
- [ ] What do the soft limit and hard limit of `RLIMIT_NOFILE` mean?
- [ ] How does `EMFILE` differ from `ENFILE`?
- [ ] Why are ephemeral port, backlog, and socket memory exhaustion distinct from FD exhaustion?
- [ ] How does `close()` differ from `shutdown()` in the TCP lifecycle?
- [ ] Why can TIME_WAIT exist even when a process holds no FDs?
- [ ] How are `/proc`, `lsof`, and `ss` used to find leaks?
- [ ] On Windows, how should `SOCKET` and handle counts be interpreted?
- [ ] How do you estimate an FD budget for a high-concurrency server?

You have mastered this topic when you can trace a socket from descriptor creation to closure, explain why resources can persist after `close()`, identify the exact scope of limits, and use OS tools to separate FD leaks from residual kernel TCP states.

## Key Terminology

| Term | Meaning |
|---|---|
| File descriptor (FD) | Non-negative integer in a process used to reference a kernel I/O resource |
| Descriptor table | Table mapping a process's FDs to kernel resources |
| Open file description | Kernel object that can be referenced by multiple descriptors on Unix |
| Socket object | Kernel socket state, including protocol state, addresses, and buffers |
| Listening socket | Server socket bound/listening and waiting for TCP connections |
| Connected socket | Dedicated socket for one connection returned by `accept()` or created via `connect()` |
| `accept()` | Dequeues a pending connection and returns a new socket descriptor for that peer |
| `dup()` | Creates a new descriptor referencing the same open file description |
| `fork()` | Creates a child process; descriptors are inherited and reference shared resources |
| `FD_CLOEXEC` | Flag requesting the descriptor be closed upon successful `exec()` |
| `RLIMIT_NOFILE` | Per-process file descriptor limit on Unix/Linux |
| `EMFILE` | Process reached its own file descriptor limit |
| `ENFILE` | System-wide file table resources exhausted/reached limit |
| `shutdown()` | Disables one or both communication directions of a socket |
| `close()` | Closes a process's descriptor and decrements the reference to the resource |
| `TIME_WAIT` | Kernel TCP state retained after closing to handle old segments/final ACK |
| `CLOSE_WAIT` | State after receiving FIN from peer, waiting for local app to close |
| FD leak | Descriptors not freed promptly, causing FD counts to grow unexpectedly |
