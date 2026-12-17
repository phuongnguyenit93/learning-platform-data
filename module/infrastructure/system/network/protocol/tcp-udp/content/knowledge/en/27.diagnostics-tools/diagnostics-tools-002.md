# lsof: Mapping Sockets to Processes

When a TCP/UDP service fails to start, a port is already occupied, or a connection looks unusual, the first question is usually: **which process is holding this socket?** The `lsof` tool answers this by listing open files held by processes. On Unix-like operating systems, sockets are also represented as file descriptors, so `lsof` can link network information with the process, PID, user, and descriptor holding the socket.

`lsof` is useful when you need to find the process in `LISTEN` on a TCP port, view `ESTABLISHED` connections, locate UDP endpoints, or inspect which sockets a PID is using. However, the output is a point-in-time snapshot when the command runs. Permissions, network namespaces, containers, races when processes exit, and multiple processes sharing a socket can all affect interpretation.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, **Diagnostics Tools** chapter. It focuses on using `lsof` to map sockets to processes, reading the output, handling common scenarios, and combining it with `ss`, `netstat`, Wireshark, or application logs.

## Objectives

After this lesson, you will be able to:

- Explain why sockets appear in a process's file descriptor list.
- Read the `COMMAND`, `PID`, `USER`, `FD`, `TYPE`, and `NAME` columns of `lsof`.
- Find the process in `LISTEN` on a specific TCP port.
- List TCP connections and UDP endpoints.
- Filter sockets by PID, port, protocol, address, or IP family.
- Understand when administrative privileges are needed and why output may be incomplete.
- Recognize limitations when multiple processes share a socket or sockets change during inspection.
- Use `lsof` alongside `ss`, `fuser`, `netstat`, and OS tools to verify findings.

## 1. What is lsof?

The name `lsof` comes from "list open files". On Unix and similar operating systems, many resources are accessed by processes through file descriptors, including:

- Regular files and directories.
- Pipes and FIFOs.
- Terminals and devices.
- Network sockets and Unix domain sockets.

When an application creates a TCP socket, binds to an address/port, or establishes a connection, the kernel allocates a socket object. The process holds a file descriptor referencing that socket. `lsof` reads the process and descriptor information that the OS permits access to, and displays the association between the process and the socket.

~~~text
Application / Process
       |
       | file descriptor, e.g., FD 7
       v
Process descriptor table
       |
       v
Socket object in kernel
       |
       +---- Local IP:port
       +---- Remote IP:port
       +---- TCP state or UDP endpoint
       |
       v
     Network
~~~

`lsof` does not initiate connections, send packets, or alter socket state. It is a local observation tool that answers which process holds a reference to a socket at the time of the query.

### Sockets are file descriptors, not regular files

In the output, a socket typically has `TYPE` set to `IPv4`, `IPv6`, or `unix`, and `FD` may have a suffix indicating access mode. For example:

- FD `7u`: descriptor number 7 opened for read/write.
- FD `3r`: descriptor number 3 read-only.
- FD `5w`: descriptor number 5 write-only.

For TCP sockets, a descriptor can represent a socket in `LISTEN` or a specific connection. For UDP, a descriptor usually represents a socket bound to a local endpoint; UDP does not have a `LISTEN` state like TCP.

## 2. Installation and access permissions

`lsof` is usually preinstalled or available through the package manager on Linux and macOS.

On Debian/Ubuntu:

~~~bash
sudo apt install lsof
~~~

On Fedora/RHEL family:

~~~bash
sudo dnf install lsof
~~~

On macOS, `lsof` is typically included with the system. If not found, check `PATH` and system utilities before installing separately.

### Why is sudo often needed?

Regular users can usually only view full file descriptor details for processes they have permission to inspect. When checking sockets owned by other users, system processes, or services running with elevated privileges, `lsof` may omit entries or fail to read some information.

~~~bash
lsof -nP -iTCP:8080
sudo lsof -nP -iTCP:8080
~~~

Use administrative privileges only within authorized scope. Output can reveal process names, users, internal addresses, ports, and service structure. Protect the output when sharing.

## 3. Structure of lsof output

Illustrative example:

~~~text
COMMAND    PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
api-server 2410 app    7u  IPv4  81234      0t0  TCP *:8080 (LISTEN)
api-server 2410 app    9u  IPv4  81241      0t0  TCP 192.0.2.10:8080->192.0.2.50:53122 (ESTABLISHED)
worker     2577 app    5u  IPv6  92311      0t0  TCP [2001:db8::10]:443->[2001:db8::20]:51000 (ESTABLISHED)
~~~

Common columns:

| Column | Meaning |
|---|---|
| COMMAND | Command or process name |
| PID | Process ID |
| USER | User owning the process |
| FD | File descriptor and access mode |
| TYPE | Object type, such as IPv4, IPv6, or unix |
| DEVICE | Device/kernel information depending on the OS |
| SIZE/OFF | Size or offset; for sockets, usually not payload size |
| NODE | Node ID; for sockets, may be the socket inode |
| NAME | Address, port, endpoint pair, or state |

### Reading the NAME column

Common formats:

- `TCP *:8080 (LISTEN)`: TCP socket listening on the IPv4 wildcard.
- `TCP 127.0.0.1:8080 (LISTEN)`: bound to IPv4 loopback only.
- `TCP [::]:8080 (LISTEN)`: IPv6 wildcard; whether it accepts IPv4-mapped traffic depends on socket and OS configuration.
- `TCP 192.0.2.10:53122->198.51.100.20:443 (ESTABLISHED)`: TCP connection with local and remote endpoints.
- `UDP *:5353`: UDP socket bound to local port 5353; no TCP-style LISTEN state.

Exact address and state formatting depends on the platform, `lsof` build, and OS. Use the `-nP` options to keep IP addresses and ports numeric, keeping output consistent and avoiding slow DNS/service-name lookups.

## 4. Finding the process in LISTEN on a TCP port

This is a common scenario when an application reports `address already in use` or `port already allocated`.

Find the process listening on TCP port 8080:

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Find the listener on TCP port 443:

~~~bash
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
~~~

Find all TCP listeners:

~~~bash
sudo lsof -nP -iTCP -sTCP:LISTEN
~~~

Meaning of the options:

- `-iTCP`: select Internet sockets using TCP.
- `:8080`: restrict to port 8080.
- `-sTCP:LISTEN`: restrict to TCP state LISTEN.
- `-n`: do not resolve IP addresses to hostnames.
- `-P`: do not convert port numbers to service names.

If the command returns a PID, you can inspect process details:

~~~bash
ps -fp 2410
~~~

Replace the example PID with the actual PID. Before restarting or stopping a process, verify that it is the expected service and check the impact on users or other workloads. Finding a PID does not automatically mean the process should be terminated.

### Outputting only the PID

You can ask `lsof` to print only the PID:

~~~bash
sudo lsof -t -nP -iTCP:8080 -sTCP:LISTEN
~~~

This output is convenient for scripts, but drops the command name, user, FD, and endpoint. During manual diagnostics, inspect the full output first to avoid acting on the wrong PID.

## 5. Listing TCP connections

View TCP connections in the `ESTABLISHED` state:

~~~bash
sudo lsof -nP -iTCP -sTCP:ESTABLISHED
~~~

View TCP connections involving a port:

~~~bash
sudo lsof -nP -iTCP:443
~~~

View network sockets of a single process:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

In the last command, `-a` requires combining selection criteria with AND: descriptors must belong to the chosen PID AND be Internet sockets. Omitting `-a` causes `lsof` selection groups to be combined with OR by default, which can return far more files than expected.

### Distinguishing local and remote endpoints

For an `ESTABLISHED` line, read `NAME` in the form:

~~~text
local-address:local-port->remote-address:remote-port
~~~

Example:

~~~text
TCP 192.0.2.10:53122->198.51.100.20:443 (ESTABLISHED)
~~~

This can be interpreted as:

- Local IP: 192.0.2.10.
- Local ephemeral port: 53122.
- Remote IP: 198.51.100.20.
- Remote service port: 443.
- TCP state: ESTABLISHED.

This is the perspective of the host running `lsof`. If there is NAT, a proxy, or a load balancer, the endpoints seen on this host may differ from the endpoints observed on another host.

## 6. Listing UDP sockets

Find UDP endpoints:

~~~bash
sudo lsof -nP -iUDP
~~~

Find UDP port 5353:

~~~bash
sudo lsof -nP -iUDP:5353
~~~

Find UDP port 53:

~~~bash
sudo lsof -nP -iUDP:53
~~~

UDP does not have a handshake or connection state machine like TCP. Therefore, do not use `-sTCP:LISTEN` to filter UDP. A UDP socket can bind to a port and receive datagrams without showing a `LISTEN` state.

### UDP connected sockets

An application can call `connect()` on a UDP socket to set a default peer. This does not perform a TCP handshake and does not prove the remote endpoint is ready. The kernel uses that peer as the default destination for sends and may filter received datagrams by peer depending on the API/platform.

Consequently, UDP output may show a remote endpoint or only a local bind endpoint. Interpret `connect()` on UDP according to datagram semantics, not as an established TCP connection.

## 7. Filtering by PID, user, host, and address family

### By PID

View file descriptors of a process:

~~~bash
sudo lsof -p 2410
~~~

View only Internet sockets of the process:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

View all TCP sockets of the PID:

~~~bash
sudo lsof -nP -a -p 2410 -iTCP
~~~

### By user

View Internet sockets owned by user `app`:

~~~bash
sudo lsof -nP -u app -i
~~~

The username must exist on the host. Some `lsof` versions support complex user expressions; when exact filtering is needed, verify syntax in your OS's man page.

### By address or host

`lsof` supports Internet address expressions via the `-i` option. Example:

~~~bash
sudo lsof -nP -i@192.0.2.10
~~~

Filter TCP port 443:

~~~bash
sudo lsof -nP -iTCP:443
~~~

Filter IPv4 or IPv6:

~~~bash
sudo lsof -nP -i4
sudo lsof -nP -i6
~~~

If you need a specific address, check how your `lsof` version interprets hostnames, addresses, protocols, and ports in `-i` expressions. Use `-n` to prevent name resolution from slowing down or altering the output.

### AND and OR in selection

`lsof` accepts multiple selection criteria. By default, multiple selection groups may be combined with OR. The `-a` option forces AND combination.

Example finding Internet sockets of a PID:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

Example finding TCP listeners on port 8080 without combining a PID:

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

When output is too broad, add `-a` and recheck selection groups rather than assuming conditions were combined like shell expressions.

## 8. Finding Unix domain sockets

Not every socket uses IP and TCP/UDP. Local applications may communicate over Unix domain sockets, commonly used for IPC between processes on the same host.

List Unix domain sockets:

~~~bash
sudo lsof -U
~~~

Find a socket by path if the socket name is displayed:

~~~bash
sudo lsof -nP | grep '/run/example.sock'
~~~

Unix domain sockets have no network IP/port. If a local service does not appear under `-i`, check `-U` or the socket path in the application configuration.

## 9. Understanding TCP states when reading lsof

`lsof` can display the TCP state alongside the endpoint. Important states include:

| State | Meaning |
|---|---|
| LISTEN | Socket waiting for new connection requests |
| ESTABLISHED | Connection is established and can transfer data |
| SYN_SENT | Local side sent SYN and is waiting for a reply |
| SYN_RECEIVED | Received SYN and waiting for the next handshake step |
| FIN_WAIT_1 | Local side sent FIN and is waiting for ACK/further close |
| FIN_WAIT_2 | Local FIN was ACKed; waiting for peer to close its send direction |
| CLOSE_WAIT | Peer sent FIN; local application has not closed its send direction |
| LAST_ACK | Local side sent FIN after receiving peer's FIN and is waiting for final ACK |
| TIME_WAIT | TCP holds wait state to handle delayed segments and ensure clean connection termination |

These states are TCP states, not process states. For example, `CLOSE_WAIT` usually indicates the peer closed its send direction, but the local application has not yet closed its socket. Many persistent `CLOSE_WAIT` sockets may suggest the application forgot to close or a cleanup path is stuck.

`TIME_WAIT` is normally a standard state after an endpoint actively closes a connection. Do not treat every `TIME_WAIT` as a leak or bug.

## 10. Using lsof to troubleshoot common issues

### Scenario A: Application reports port already in use

Suppose the server cannot bind TCP port 8080.

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Procedure:

1. Identify the PID and command holding the listener.
2. Check user and FD to see which account the service runs under.
3. Inspect process details with `ps` or the service manager.
4. Determine whether it is the expected instance, a stale instance, or another application.
5. Check bind address configuration and IPv4/IPv6.
6. Only restart or stop the process according to authorized operational procedures.

Do not automatically run `kill` immediately after obtaining a PID. The PID may have been reused or the listener may belong to a critical service.

### Scenario B: Incoming connections to the server from an unknown process

View TCP connections:

~~~bash
sudo lsof -nP -iTCP -sTCP:ESTABLISHED
~~~

Filter by service port:

~~~bash
sudo lsof -nP -iTCP:8443
~~~

Read `COMMAND`, `PID`, `USER`, and local/remote endpoints. Then correlate the PID with application logs, connection IDs, and request timestamps.

### Scenario C: A process has too many outbound connections

~~~bash
sudo lsof -nP -a -p 2410 -iTCP
~~~

Count connection lines per PID or remote endpoint with an appropriate output-processing tool. Check:

- Are there many connections to the same remote service?
- Have connections remained `ESTABLISHED` for too long?
- Are there unusually many `CLOSE_WAIT` or `SYN_SENT` sockets?
- Does the application have proper connection pooling and timeouts?
- Is the downstream slow or unresponsive?

`lsof` shows open sockets; it does not by itself identify the cause of latency or packet loss. Combine with `ss`, metrics, logs, and packet captures.

### Scenario D: UDP service is not receiving datagrams

Find the process holding the UDP endpoint:

~~~bash
sudo lsof -nP -iUDP:9000
~~~

If the socket exists, check:

- Whether the bind address is wildcard or loopback-only.
- Whether the actual port matches configuration.
- Whether the process is running in a different network namespace.
- Whether the firewall allows incoming datagrams.
- Whether the socket receive queue is dropping packets.
- Whether the application receives datagrams but the parser rejects them.

`lsof` only confirms the socket is open; it does not prove packets arrived at the host or were processed by the application.

### Scenario E: Many CLOSE_WAIT sockets

~~~bash
sudo lsof -nP -iTCP -sTCP:CLOSE_WAIT
~~~

`CLOSE_WAIT` appears after the peer sends FIN and the local TCP stack notifies the application of EOF. The application must close the socket once done processing. If the state accumulates, check:

- Does the code handle EOF on every branch?
- Do exceptions bypass cleanup?
- Are workers holding references to the socket for too long?
- Are callbacks or async tasks failing to complete?
- Is the connection pool returning sockets in the wrong state?

Do not conclude from a single snapshot. Take multiple samples over time and compare against the active connection count.

## 11. Limitations and cases requiring caution

### Output is a snapshot

While `lsof` is running, processes may exit, sockets may close, or ports may be reused. A line of output may no longer be accurate right after the command finishes.

If results change rapidly:

- Re-run `lsof` and compare timestamps.
- Record the PID along with the timestamp.
- Check process start time if you need to distinguish a reused PID.
- Use `ss` or OS tools to verify socket state.
- Use packet capture if you need to know which packets actually traverse the interface.

### Multiple processes may reference the same socket

Socket descriptors can be inherited across `fork`, duplicated, or shared among threads/processes depending on application architecture. Therefore, multiple PIDs may appear for the same socket inode or the same endpoint.

Do not assume one socket always has a single line or a single PID. Inspect FD, inode, process tree, and socket activation mechanisms.

### Permissions and procfs

On Linux, `lsof` typically relies on information in `/proc` and kernel interfaces. `hidepid` settings, container isolation, user permissions, or security policies can make output incomplete.

If `lsof` does not show a PID:

- Check the privileges used to run the command.
- Check whether the process is in another namespace.
- Verify `lsof` version compatibility with the kernel.
- Check whether the socket belongs to a kernel service or an object not exposed as a user process file descriptor.

### Network namespaces and containers

Each network namespace can have its own interface, routing, and socket tables. A command run inside a container may only see processes and sockets within the namespace it is allowed to observe.

When investigating containers:

1. Identify the container and its corresponding host PID.
2. Check the process's network namespace.
3. Run `lsof` in the right environment or from the host with appropriate privileges.
4. Compare ports inside the container with ports published/NATed to the host.
5. Use `ss` in the appropriate namespace to verify socket state.

Port 8080 inside a container may be published as port 18080 on the host. `lsof` inside the container and `lsof` on the host may show different endpoints because they observe different layers.

### IPv4 and IPv6

An IPv6 wildcard listener may or may not accept IPv4-mapped connections depending on dual-stack socket and OS configuration. If a port appears in use but `lsof` only shows IPv6, inspect bind options and separate IPv4 listeners.

Do not deduce that an IPv6 listener always covers the same scope as IPv4. Verify with `ss`, application configuration, and controlled connection tests from both address families.

## 12. Combining lsof with other tools

`lsof` answers which process holds a socket. Other tools add perspectives on socket state, traffic, or platform-specific mappings.

| Tool | Primary information | Example |
|---|---|---|
| lsof | PID, FD, user, endpoint, and socket state | sudo lsof -nP -iTCP:8080 |
| ss | Socket table and TCP state; can show process | sudo ss -lntp |
| fuser | PIDs using a file or port | sudo fuser -v 8080/tcp |
| netstat | Network connections and listeners on legacy systems | netstat -ano on Windows |
| Wireshark | Packets, handshakes, retransmissions, and decoded payloads | Display filter by TCP/UDP |
| tcpdump | Capture packets with BPF filters | tcpdump -ni eth0 tcp port 443 |
| ps | Process information | ps -fp 2410 |

### Linux: ss

View TCP listeners with processes:

~~~bash
sudo ss -lntp
~~~

View TCP/UDP sockets:

~~~bash
sudo ss -tunap
~~~

`ss` is typically faster and more direct when viewing the socket table. `lsof` is more useful when you want to see what other file descriptors the same PID has open.

### fuser

Find the PID using TCP port 8080:

~~~bash
sudo fuser -v 8080/tcp
~~~

`fuser` can assist in finding processes using a resource, though its output and capabilities vary by OS.

### Windows

`lsof` is not a built-in tool on Windows. You can use PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

Look up PID:

~~~powershell
Get-Process -Id 2410
~~~

For UDP endpoints:

~~~powershell
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Or use `netstat`:

~~~powershell
netstat -ano
~~~

The PID column in `netstat -ano` can be passed to `Get-Process` to find the process. Administrative privileges may be required to see full details for processes owned by other users.

## 13. Scripting and machine-readable output

For automated script processing, `lsof` supports field-selected output. For example, print only PIDs:

~~~bash
sudo lsof -t -nP -iTCP:8080 -sTCP:LISTEN
~~~

For machine-readable output, `lsof` provides the `-F` field output option. Example:

~~~bash
sudo lsof -nP -Fpcfn -iTCP:8080
~~~

Selected fields must be parsed according to the `lsof` documentation for the installed version. Do not parse columnar output by assuming fixed whitespace: command names, endpoints, and filenames can contain spaces or vary in length.

When writing scripts:

- Check exit codes and the empty-result case.
- Handle multiple PIDs or multiple sockets.
- Do not assume a PID still exists after `lsof` returns.
- Do not pass unverified output as arguments to destructive actions.
- Record timestamps and hostnames to aid later investigation.

## 14. Diagnostic workflow by question

### Who is holding this port?

1. Run `lsof` with the specific protocol and port.
2. Use appropriate privileges if output is incomplete.
3. Identify PID, command, user, and FD.
4. Verify the process with `ps` or the service manager.
5. Check bind address and IPv4/IPv6.
6. Cross-check deployment configuration before changing the process.

### Where is this process connecting?

1. Filter by PID and Internet sockets.
2. Read local/remote endpoints.
3. Distinguish TCP states from UDP endpoints.
4. Repeat snapshots if states change rapidly.
5. Cross-check destinations against configuration and application logs.
6. Use packet capture to confirm actual traffic.

### Why is the connection count rising continuously?

1. Take snapshots of `ESTABLISHED` and related states.
2. Group by PID and remote endpoint.
3. Track across multiple timestamps.
4. Check connection pools, timeouts, and cleanup.
5. Measure request rate, downstream latency, and retries.
6. Use `ss` and metrics to distinguish legitimate connections from leaks.

### A port has a socket, yet clients still cannot connect?

1. Verify the listener is bound to the right interface/address.
2. Check IPv4/IPv6 and network namespaces.
3. Inspect firewall, routing, and NAT.
4. Capture SYN on the server and client.
5. Check backlog, process health, and TCP state.
6. Cross-check application logs to see whether failure happens before or after `accept()`.

## 15. Protecting information during diagnostics

`lsof` output can expose service names and system users, internal ports and remote addresses, deployment topology, PIDs, command lines or file paths, as well as connections to partner systems.

Only collect and share output within authorized scope. Before placing output into tickets or public documentation, consider redacting internal addresses, usernames, hostnames, and unnecessary details. Do not place credentials or secrets on command lines or in logs.

## 16. Common misconceptions

- **lsof only lists files on disk.** False. It also lists sockets, pipes, devices, and other file descriptors.
- **Every socket is a TCP connection.** False. There are UDP sockets, Unix domain sockets, and other socket types.
- **UDP has a LISTEN state like TCP.** False. A UDP socket can bind to a port, but does not use the TCP `LISTEN` state.
- **A PID appearing means that process exclusively owns the socket.** False. Descriptors can be inherited or shared.
- **No output means the port is definitely unused.** False. Permissions, namespaces, races, and tool limitations can leave results incomplete.
- **A line of lsof output always reflects the current state.** False. It is a snapshot; sockets can change immediately after the query.
- **Finding a PID means you can kill it right away.** False. Verify the process and operational impact before stopping it.
- **lsof proves packets reached the application.** False. It shows the socket/FD is open, not that packets were received or processed.
- **A port inside a container is always the same as the host port.** False. Port publishing and NAT can map them differently.
- **lsof replaces Wireshark or ss.** False. `lsof` maps processes/FDs; `ss` inspects the socket table; Wireshark/`tcpdump` observe packets.

## 17. Self-check

**Question 1:** Why can `lsof` map a socket to a PID?

**Answer:** Because sockets are held by processes through file descriptors; `lsof` links descriptors inside a process with the socket object information provided by the kernel.

**Question 2:** Which command finds the TCP listener on port 8080?

**Answer:** `sudo lsof -nP -iTCP:8080 -sTCP:LISTEN`.

**Question 3:** Why should `-nP` be used during diagnostics?

**Answer:** `-n` prevents resolving IP addresses to hostnames, and `-P` keeps ports numeric instead of service names. Output stays consistent and avoids slow lookups.

**Question 4:** Does a UDP socket have a LISTEN state like TCP?

**Answer:** No. UDP has no TCP connection state machine; a socket can bind to a local port and receive datagrams.

**Question 5:** Why can multiple PIDs appear for the same socket?

**Answer:** A socket descriptor can be inherited across `fork`, duplicated, or shared among processes. Inspect FD, inode, and the process tree.

**Question 6:** Does `lsof` prove packets reached the application?

**Answer:** No. `lsof` shows that a process holds the socket; application logs, socket counters, or packet captures are needed to confirm whether packets were received and processed.

## Key takeaways

`lsof` maps a process's file descriptors to the sockets it holds. Use `-iTCP` and `-sTCP:LISTEN` to find TCP listeners, `-iTCP` to view TCP connections, `-iUDP` to find UDP endpoints, `-p` to filter by PID, and `-a` to combine criteria with AND. `-nP` keeps addresses and ports numeric. Read `COMMAND`, `PID`, `USER`, `FD`, `TYPE`, `NODE`, and `NAME` to identify the process and endpoints; remember that output is only a snapshot and sockets may be shared across multiple processes. When output is incomplete, check permissions, IPv4/IPv6, and network namespaces. Combine `lsof` with `ss`, `fuser`, PowerShell, logs, and packet captures to verify root causes before modifying or stopping processes.
