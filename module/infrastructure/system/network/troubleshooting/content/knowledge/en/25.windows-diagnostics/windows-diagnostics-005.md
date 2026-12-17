# Identifying Sockets, Listening Processes, and Ports in Use

An API running on Windows fails after deployment with “port 8443 already in use”. An administrator sees many lines containing **:8443** in netstat and assumes multiple processes are competing for the port. On another host, a Windows Service reports **Running**, yet external users cannot reach TCP/8443. An operator considers disabling the firewall or terminating the first PID listed in netstat. Both actions risk causing a larger outage without knowing **which socket is LISTENing, which address it binds, which PID actually owns it, and at which layer traffic is blocked**.

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to build a disciplined workflow for identifying sockets, listening processes, TCP/UDP ports, and active connections on Windows, then correlating them with DNS, IP, routing, firewalls, TCP, TLS, HTTP/gRPC, and logs to isolate root causes rather than changing settings by guesswork.

Addresses in **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, hostname **api.example.test**, PIDs, ports, and log snippets in this lesson are **illustrative examples only**. Read-only commands assume administrative visibility on the target host and service; TCP/HTTP probes target authorized endpoints only. Never stop services, open firewalls, delete reservations, or reassign ports without evidence and approval.

## 1. Service Ports Differ from Sockets and Connections

A port such as **TCP/443** is only a transport identifier. Seeing the number 443 in output **does not mean a process is listening on 443**.

| Concept | Example | What it actually confirms |
| --- | --- | --- |
| TCP listener | 0.0.0.0:8443 LISTEN | A TCP socket is waiting for new connections on the bound address/port |
| TCP connection | 192.0.2.10:8443 ↔ 198.51.100.25:53120 ESTABLISHED | A TCP session completed the handshake per kernel state |
| Client ephemeral port | 198.51.100.25:53120 → 192.0.2.10:8443 | Source port used by the client for an outbound session |
| UDP endpoint | 0.0.0.0:5353 or specific address | A UDP socket is bound; **UDP has no TCP LISTEN/ESTABLISHED** |
| Firewall rule | Inbound TCP 8443 allow per profile/conditions | Policy permits matching scope; **does not create a listener** |
| Service status | Windows Service = Running | Service Control Manager considers the service running; **does not prove port binding** |
| HTTP.sys URL reservation | URLACL for a URL prefix | Permission to register a URL prefix; **not itself a TCP listener** |
| DNS record | api.example.test → 192.0.2.10 | Name resolves to IP; **does not prove port is open** |

For TCP, servers typically call **bind → listen → accept**. Clients call **connect**, creating a socket with a source IP:port and remote IP:port. For UDP, an application binds a port to receive datagrams without a TCP handshake.

### Identifying a TCP connection

In practice, a TCP connection is identified by the 5-tuple:

\[
(\text{protocol},\ \text{local IP},\ \text{local port},\ \text{remote IP},\ \text{remote port})
\]

Observed from the server, **local port** is typically the service port; observed from the client, **remote port** is the service port while local port is usually ephemeral. **One local port can appear in many ESTABLISHED rows** across distinct remote endpoints; that is not evidence of a port conflict.

## 2. TCP States to Distinguish

| Common TCP state | Practical meaning | Pitfall |
| --- | --- | --- |
| **Listen** | Socket is accepting new TCP connection requests | Does not guarantee firewall permits or app is healthy |
| **SynSent** | Client initiated handshake, waiting for SYN-ACK | Could be route, filter, server, or return path |
| **SynReceived** | Receiver got SYN, waiting for handshake completion | Check SYN backlog, ACK, SYN flood, or packet loss |
| **Established** | TCP handshake completed | Does not guarantee TLS, HTTP, or gRPC success |
| **FinWait1/FinWait2** | Active closer completing teardown | Not inherently a socket leak |
| **CloseWait** | Peer sent FIN, local app has not closed socket yet | If persistent and growing, inspect code/reader |
| **LastAck** | Waiting for final FIN ACK from local side | May require inspecting app/return path |
| **TimeWait** | Kernel retains state post-close to preserve TCP semantics | Not a listener; many rows do not automatically mean port exhaustion |
| **Closing** | Simultaneous close on both sides | Inspect the specific flow rather than assuming error |
| **Bound** or other states | Socket in bind/OS-specific state | Depends on tool and Windows version |

**LISTEN** indicates an endpoint accepting connections, **ESTABLISHED** indicates an active connection, and **TIME_WAIT** belongs to connection teardown. Never mix states when counting “ports in use”.

## 3. Diagnostic Chain from Service Name to Socket

~~~mermaid
flowchart TD
    A["User reports api.example.test:8443 unreachable"] --> B["Identify DNS A/AAAA and real destination IP"]
    B --> C["Identify TCP vs UDP protocol, source, and port"]
    C --> D["On server: is a Listen/UDP endpoint bound to right IP?"]
    D --> E{"Endpoint found?"}
    E -->|No| F["Check process/service, bind errors, config, reservations"]
    E -->|Yes| G["Trace OwningProcess → PID → process/service/HTTP.sys"]
    G --> H["Test loopback, local NIC, remote client, IPv4/IPv6"]
    H --> I{"TCP connect succeeds?"}
    I -->|No| J["Routes, firewall/WFP, NAT/LB, SYN/SYN-ACK captures"]
    I -->|Yes| K["TLS SNI/certificate, HTTP/gRPC, request logs"]
    F --> L["Record direct mechanism and root cause if evidenced"]
    J --> L
    K --> L
~~~

**Order matters:** before stating “port 8443 is closed”, confirm whether traffic uses **TCP or UDP**, which **IP** (IPv4/IPv6), which **source**, which **address/port** the app expects to bind, and whether a **reverse proxy/load balancer** sits in front.

## 4. Collecting Initial Context on Windows

Read-only PowerShell commands (no configuration changes):

~~~powershell
Get-Date -Format o
$env:COMPUTERNAME
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Capture:

- Host, OS, ISO timestamp with timezone, request source, and error message.
- Server NICs/IPs: public/private IPs, loopback, IPv6 link-local/global, and DNS.
- Which IP the FQDN resolved to, and whether the app chose A or AAAA.
- Expected port and real transport: TCP/443, TCP/8443, UDP/53, UDP/443 for QUIC...
- Whether a VIP/LB/CDN/HTTP proxy stands in front of the host; internal server IPs may not be what clients connect to directly.
- Service name, process executable, app binding config, and expected deployed version.

DNS on Windows:

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
~~~

These are documentation example names, not live hostnames to probe right away. DNS success only confirms resolution; **never infer a server listener exists** from an A/AAAA record.

## 5. Get-NetTCPConnection: Finding Listeners on the Target Port

Modern Windows PowerShell command (`NetTCPIP` module, varies by Windows version):

~~~powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort,LocalAddress |
  Select-Object LocalAddress,LocalPort,State,OwningProcess
~~~

To check port **8443**:

~~~powershell
Get-NetTCPConnection -LocalPort 8443 -State Listen |
  Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize
~~~

Hypothetical output:

~~~text
LocalAddress   LocalPort State  OwningProcess
------------   --------- -----  -------------
0.0.0.0        8443      Listen 7420
::             8443      Listen 7420
~~~

**Explanation:** PID 7420 owns listeners/endpoint representations bound to port 8443; still verify the actual app/socket and IPv4/IPv6 behavior. **0.0.0.0** typically means binding all suitable local IPv4 addresses; **::** is IPv6 unspecified, where whether an IPv6 listener accepts IPv4-mapped connections depends on dual-mode/`IPv6Only` socket options and OS/configuration. Do not infer both protocols work from a single row.

### Reading all connections, not just listeners

~~~powershell
Get-NetTCPConnection -LocalPort 8443 |
  Sort-Object State,RemoteAddress |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
~~~

A single listener can have **hundreds of Established rows** sharing local port 8443 across different remote IPs/ports. Never count “hundreds of processes hogging 8443”; count **distinct `OwningProcess`**, states, and per-connection tuples.

## 6. Distinguishing LocalPort and RemotePort

If observing on a **Windows client** calling the API:

~~~powershell
Get-NetTCPConnection -State Established |
  Where-Object { $_.RemotePort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

Example:

~~~text
LocalAddress   LocalPort   RemoteAddress   RemotePort  State
192.0.2.25     53120       203.0.113.80    8443        Established
~~~

Port **53120** is the client's ephemeral source port, while **8443** is the peer's service port for this session. Running **Get-NetTCPConnection -LocalPort 8443** on the client and finding nothing **does not mean the client cannot reach service 8443**: 8443 is **`RemotePort`** in the client session.

Likewise, on the server:

~~~text
LocalAddress   LocalPort   RemoteAddress   RemotePort  State
203.0.113.80   8443        192.0.2.25      53120       Established
~~~

Local/remote is relative to each host, not a global fixed label. When NAT translates addresses/ports, the server-side tuple can also differ from the client-side tuple.

## 7. Tracing a Listener PID Back to Its Process

**OwningProcess** in `Get-NetTCPConnection` is the PID Windows assigned to the endpoint at snapshot time. For example, PID **7420**:

~~~powershell
$ownerPid = 7420
Get-Process -Id $ownerPid |
  Select-Object Id,ProcessName,StartTime,Path
~~~

To inspect command line/executable metadata with appropriate permissions:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Process -Filter "ProcessId = $ownerPid" |
  Select-Object ProcessId,Name,ExecutablePath,CommandLine
~~~

**Security note:** Command lines can contain tokens, sensitive paths, or customer data; collect only required fields, store in restricted channels, and never paste raw secrets into tickets. **Path, CommandLine, and StartTime** may be unreadable for protected processes or due to permissions; that alone is not evidence of a suspicious process.

### Never use $PID to store OwningProcess

In PowerShell, **$PID** is an automatic variable holding the current PowerShell process ID and should not be overwritten. Use **$ownerPid** or another variable name. Avoid:

~~~powershell
# DO NOT assign another PID to $PID:
# $PID = 7420
~~~

### One port can have multiple bindings

When filtering by port, **do not take only the first row and ignore the rest**. Listeners may exist for a specific IPv4 address, loopback, IPv6, or other IPs. Capture all of them:

~~~powershell
$listeners = @(Get-NetTCPConnection -LocalPort 8443 -State Listen -ErrorAction SilentlyContinue)
$listeners | Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize
$listeners |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue } |
  Select-Object Id,ProcessName,StartTime
~~~

If no listener appears at snapshot time, **it does not prove the port is permanently closed**: the process may have crashed/restarted, use dynamic ports, bind another interface, or run on a different node behind load balancing.

## 8. Which Service Corresponds to a PID?

Many apps run as a **Windows Service**; a service may own its own process or **share `svchost.exe`** with other services. Run:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Select-Object Name,DisplayName,State,StartName,ProcessId
~~~

Equivalent cross-check command:

~~~powershell
tasklist /svc /FI "PID eq 7420"
~~~

If output is empty, the PID may belong to an **interactive app, scheduled task, unregistered background process, or an already exited process**. Never treat “no service” as automatically malicious.

Checking a known service by configured name:

~~~powershell
Get-Service -Name "ExampleApiSvc"
Get-CimInstance Win32_Service -Filter "Name = 'ExampleApiSvc'" |
  Select-Object Name,State,StartMode,PathName,ProcessId
~~~

**`ExampleApiSvc` is illustrative only.** `Running` status means the Service Control Manager considers the service running, **not a guarantee that the listener exists**: the app may still be initializing, a worker may have crashed, dependencies may be down, or it may use a different port.

## 9. PID 4/System and HTTP.sys: Do Not Rush to Terminate Processes

On Windows, services using **HTTP.sys** can display listeners under **PID 4 / System** rather than the request-handling application's PID. IIS, some self-hosted HTTP APIs, and Windows components can use kernel-mode HTTP listeners and URL routing.

Read-only commands:

~~~powershell
Get-NetTCPConnection -LocalPort 443 -State Listen |
  Select-Object LocalAddress,LocalPort,OwningProcess
netsh http show servicestate
netsh http show urlacl
netsh http show sslcert
netsh http show iplisten
~~~

Distinguish clearly:

| Command/info | What does it tell you? | What does it NOT prove? |
| --- | --- | --- |
| `Get-NetTCPConnection`, PID 4 | Kernel-owned TCP endpoint on observed port | Which specific app serves every request |
| `netsh http show servicestate` | HTTP service registrations/URL groups/request queues | That all URLs work and backends are healthy |
| `netsh http show urlacl` | URL prefix reservation permissions | That the port is currently LISTENing |
| `netsh http show sslcert` | HTTP.sys SSL certificate bindings | That clients trust the cert or real TLS succeeds |
| `netsh http show iplisten` | Configured HTTP.sys IP listen list if any | All Windows TCP sockets |

**Never kill PID 4/System.** Trace HTTP.sys URL registrations/request queues, Windows Services/IIS app pools, and application logs to identify the logical owner. A URLACL existing does not mean a program is listening; an SSL binding existing does not guarantee the certificate is unexpired or hostname/SNI is valid.

## 10. netstat: Fallback Option and How to Read It Properly

Commands in PowerShell/CMD:

~~~powershell
netstat -ano -p tcp
netstat -ano -p udp
~~~

To filter ports manually, you can use text filtering, **but you must inspect columns and states** rather than blindly grepping strings:

~~~powershell
netstat -ano -p tcp | findstr ":8443"
~~~

**Pitfall:** This searches both **Local Address** and **Foreign Address** for `:8443`, so matches may be outbound client connections to **remote** port 8443 rather than a local listener. Use **`Get-NetTCPConnection -LocalPort 8443 -State Listen`** whenever possible for exact filtering.

To attempt viewing executables bound to connections (often requires an elevated shell and can incur overhead):

~~~powershell
netstat -abno
~~~

**-a** shows active/listening endpoints, **-b** attempts to resolve executables, **-n** prints numeric addresses without name resolution, and **-o** prints PID. Some details may be access-denied; **do not elevate privileges unnecessarily** just to run every command. On busy hosts, `netstat -abno` can be slow; prefer read-only cmdlet filtering first.

## 11. UDP Endpoints Have No TCP LISTEN State

A program using UDP/53, UDP/123, or UDP/443 binds a port to receive datagrams; **UDP has no TCP SYN/SYN-ACK/ACK handshake, ESTABLISHED, or TIME_WAIT**. Thus you cannot verify a UDP listener with `Get-NetTCPConnection`.

~~~powershell
Get-NetUDPEndpoint |
  Sort-Object LocalPort,LocalAddress |
  Select-Object LocalAddress,LocalPort,OwningProcess

Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Or:

~~~powershell
netstat -ano -p udp
~~~

A UDP endpoint bound to `0.0.0.0:5353` does not mean every external UDP datagram reaches the app. **Firewalls, IP bindings, routes, NAT, multicast group membership, and whether the app reads datagrams** still govern behavior.

Specifically, **UDP has no LISTEN state in netstat output like TCP**; UDP lines typically show only local/foreign addresses and PID. If an HTTP/3 app uses **QUIC/UDP/443**, TCP/443 LISTENing does not prove QUIC is served, and vice versa.

### TCP and UDP on the same port number do not inherently conflict

One process using TCP/53 and another using UDP/53 can coexist by design because **the transport protocols differ**. When investigating “port 53 is in use”, always record **TCP vs. UDP** and the address family, never just the number 53.

## 12. Listening on Loopback, a Specific IP, or Wildcard?

| LocalAddress | Practical explanation | Reachable from external network? |
| --- | --- | --- |
| **127.0.0.1** | IPv4 loopback, local host only in that network stack | **Not directly** over a normal remote NIC |
| **::1** | IPv6 loopback | **Not directly** over a remote NIC |
| **192.0.2.10** | Bound to a specific host IPv4 address | Possibly, if path/firewall/route allow |
| **0.0.0.0** | IPv4 wildcard bind | Possibly on suitable local IPv4 addresses, per policy |
| **::** | IPv6 wildcard bind | IPv6 possibly; IPv4-mapped depends on dual-mode/`IPv6Only` |
| **2001:db8:20::10** | Bound to a specific IPv6 address | Depends on route, IPv6 firewall, NDP, and address lifetime |

**A socket LISTENing on `127.0.0.1:8080` can work via `localhost` yet cannot be reached directly at `192.0.2.10:8080` from another machine.** That is a binding/interface design behavior, not necessarily a firewall block.

Example:

~~~text
LocalAddress LocalPort State   PID
127.0.0.1    8080      Listen  7420
~~~

Evidence-based finding: process 7420 has a TCP listener restricted to IPv4 loopback:8080 in this snapshot. There is no evidence it listens on **192.0.2.10:8080**. If the app is meant to sit behind a local reverse proxy, loopback binding may be **intentional**: the proxy accepts external 443 and forwards to `127.0.0.1:8080`.

## 13. IPv4, IPv6, and Dual-Stack: Check Exact Family and Remote Peer

A hostname can resolve to both A and AAAA:

~~~text
api.example.test
  A    192.0.2.10
  AAAA 2001:db8:20::10
~~~

Windows users may connect over IPv6 when an app prefers AAAA, while the server has only an IPv4 listener, or IPv6 firewall policy differs. Therefore:

1. Check **`Resolve-DnsName`** for A/AAAA and the actual IP the client picks.
2. Check **`Get-NetTCPConnection -State Listen`** for matching IPv4/IPv6 bindings.
3. Run **IPv4 and IPv6 probes separately** from an authorized source.
4. Read **`RemoteAddress`** on Established connections to see the real endpoint.
5. Inspect IPv6 routes/Neighbor Discovery/firewalls if only IPv6 fails.

**Never claim `[::]:8443` always accepts IPv4**: dual-mode behavior depends on the program and OS socket settings. Some frameworks open two separate listeners; some IPv6 sockets accept IPv4-mapped connections. **Final proof comes from testing connections and checking real per-family listeners/configs**, not just wildcard notation.

When comparing hosts, an IPv4-mapped IPv6 address such as **::ffff:192.0.2.10** may appear in one stack's telemetry. Recognize it as an address representation rather than assuming NAT64 protocol translation.

## 14. Windows Dynamic/Ephemeral Port Ranges

Clients typically use an **ephemeral source port** when opening outbound TCP connections. Read dynamic allocation ranges with read-only commands:

~~~powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
netsh int ipv4 show dynamicport udp
netsh int ipv6 show dynamicport udp
~~~

**Do not assume every host's port range from a memorized number**; Windows versions, configurations, and protocol groups vary. Read the actual configuration before analyzing *ephemeral port exhaustion*.

### Excluded port ranges

Windows can reserve or exclude port ranges for system, hypervisor, or container use, and binds may be restricted accordingly:

~~~powershell
netsh int ipv4 show excludedportrange protocol=tcp
netsh int ipv6 show excludedportrange protocol=tcp
netsh int ipv4 show excludedportrange protocol=udp
netsh int ipv6 show excludedportrange protocol=udp
~~~

**A port falling inside an excluded range does not prove a process is LISTENing on that port.** Conversely, seeing no listener on a port does not guarantee an app can bind it: policies, address conflicts, permissions, namespaces/compartments, HTTP.sys URL reservations, or excluded ranges may block it. Read the **actual bind error**, OS logs, and documentation for the feature owning the reservation.

**Never delete excluded ranges or edit dynamicport ranges on production** “to free ports”. Doing so can break Hyper-V, WSL, containers, NAT, or system services; any change requires design owner, approval, and rollback.

## 15. TIME_WAIT, High Connection Counts, and Port Exhaustion Risk

Suppose an API client rapidly opens and closes short-lived connections. Netstat shows thousands of **TIME_WAIT** rows with distinct local ephemeral ports. This **does not mean the server has thousands of listeners**.

Read-only snapshots:

~~~powershell
Get-NetTCPConnection |
  Group-Object State |
  Sort-Object Count -Descending |
  Select-Object Name,Count

Get-NetTCPConnection -State TimeWait |
  Group-Object LocalAddress |
  Select-Object Name,Count
~~~

**TIME_WAIT** is a state preserving TCP teardown semantics; large counts can result from normal connection churn or high request rates. Suspect **port exhaustion** only with matching symptoms such as **connect/bind failures**, error codes, high connection volume to the same destination, ephemeral/reservation ranges, and per-process/per-time counters.

To evaluate:

- Use **`Get-NetTCPConnection -OwningProcess`** if supported, or filter objects by PID to identify the process.
- Check **unique local ports** and remote tuples, not just total `TimeWait` rows.
- Review client connection pooling, HTTP keep-alive, HTTP/2 multiplexing, retry storms, and NAT/SNAT port allocation.
- Record exact event/application socket exceptions at failure time rather than guessing from one snapshot.
- If multiple apps share the host, identify which process creates most outbound connections.

**Do not tune `TcpTimedWaitDelay` or unapproved registry/TCP timers.** Arbitrarily shortening TIME_WAIT can mask symptoms or cause harmful TCP/NAT interactions; prioritize identifying connection churn and application behavior.

## 16. Port Conflicts: Read the Exact Bind Error

When an app fails to start due to a port issue, capture the **verbatim error message**. Common Winsock errors:

| Error | Common meaning | What to check |
| --- | --- | --- |
| **WSAEADDRINUSE (10048)** | Address/port combination is already in use per bind rules | Existing listeners, binding scope, `SO_REUSEADDR`/exclusive policy |
| **WSAEACCES (10013)** | Access denied / permission or restriction applies | Excluded port range, security policy, bind constraints |
| **WSAEADDRNOTAVAIL (10049)** | Bound address does not exist / invalid in socket context | Local IP/NIC, DNS/address changes, IPv4/IPv6 family |
| **WSAENOBUFS (10055)** | Insufficient buffer/socket resources | Resource exhaustion, counters, socket allocation |
| **WSAENETUNREACH (10051)** | No route to network | Routing/VRF/VPN, not necessarily listener |
| **WSAECONNREFUSED (10061)** | Connection actively refused per response/stack | Port has no listener or active reject; check packets |
| **WSAETIMEDOUT (10060)** | Connection timed out | Filter/drop, path, unresponsive peer; check packets/routes |

These are **common** meanings, not a one-to-one mapping to root cause. A port may be used by a listener on **one specific local IP**, while a new app tries to bind **0.0.0.0 on the same port**, causing a binding conflict even if you only noticed the specific IP line earlier. A TCP service and UDP service on the same port do not automatically collide.

**`SO_REUSEADDR`/`SO_EXCLUSIVEADDRUSE`**, dual-stack sockets, HTTP.sys, and port-sharing create special cases; do not apply a naive “one port number can only belong to one process on the host” rule to every Windows architecture.

### When the port looks “free” yet bind still fails

Sequence:

1. Capture the verbatim bind error, process/service startup timestamp, and app bind IP/port config.
2. Check **TCP/UDP and IPv4/IPv6** via `Get-NetTCPConnection`/`Get-NetUDPEndpoint`.
3. Check wildcard vs. specific-address listeners, not just port number.
4. Trace `OwningProcess`, services/HTTP.sys; account for processes exiting quickly between snapshots.
5. Check excluded port ranges and related event logs after identifying the OS feature owner.
6. Verify service account permissions, unassigned IP bindings, interface renumbering, and security policies.
7. Only after verification, propose changing ports/bindings or resolving the conflict architecturally.

Never run an ad-hoc “test listener” on production to grab the port while the real app might auto-restart at any second; that test itself can trigger a new port conflict.

## 17. Windows Firewall: Having a Listener Does Not Mean Users Can Reach It

A socket can be **Listen**ing while remote inbound TCP still times out due to **Windows Defender Firewall, domain/enterprise policy, WFP callouts, security agents, cloud security groups, NAT/LB, or path ACLs**.

Read-only commands:

~~~powershell
Get-NetFirewallProfile |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction

Get-NetFirewallRule -Direction Inbound -Enabled True |
  Select-Object DisplayName,Action,Profile,Direction
~~~

The second command can return many rules. To inspect port filters for **one known rule**:

~~~powershell
Get-NetFirewallRule -DisplayName "Example HTTPS Inbound" |
  Get-NetFirewallPortFilter
~~~

**`Example HTTPS Inbound` is an illustrative name**, not a built-in default rule. You must also inspect **address/program/service/interface filters**, active policy stores, the interface's actual profile, inbound/outbound direction, and rule precedence/block rules; seeing an ALLOW port 8443 rule in the list does not prove every source is permitted.

**Do not disable all of Windows Firewall** just to prove a port is open. When verification is needed, prefer rules/counters/WFP telemetry and authorized packet captures; any test change must be tightly scoped, approved, and have a rollback plan.

## 18. Test-NetConnection: TCP Probe from the Right Source

Run from an **authorized client** against an authorized target/port:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 8443 -InformationLevel Detailed
~~~

Output may include **`RemoteAddress`, `RemotePort`, `SourceAddress`, `InterfaceAlias`, `TcpTestSucceeded`**, plus ICMP items depending on version. Do not fixate on **`PingSucceeded`**: ICMP Echo can be filtered while TCP connects, or ping can succeed while TCP is blocked.

To separate loopback/binding issues from remote paths, design comparison controls:

~~~powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8443
Test-NetConnection -ComputerName 192.0.2.10 -Port 8443
Test-NetConnection -ComputerName api.example.test -Port 8443
~~~

The example addresses represent tests **on the server with its real IP**, and the third test from **another client**. A local connect to the NIC IP can traverse the Windows stack without **testing the remote physical path**; never treat the second check as a substitute for a remote test.

| Result | Possibilities to check |
| --- | --- |
| Loopback succeeds, remote IP fails | Loopback-only bind, firewall, or route/NAT/ACL |
| Loopback fails, no listener | Process/config/startup/bind error |
| Loopback fails yet listener is on specific IP | Tested wrong address, not necessarily broken listener |
| Remote TCP succeeds, HTTPS fails | TLS SNI/certificate/trust, HTTP Host/routing/backend |
| Only IPv6 remote fails | IPv6 listener, firewall, route, ND/PMTU, AAAA endpoint |
| Client A succeeds, Client B fails | Source-specific firewall/profile, ISP/VPN, route, or proxy |

**`TcpTestSucceeded=True`** proves TCP connect succeeded from one source to one IP/port at measurement time. It **does not prove TLS certificates are valid, HTTP status is healthy, gRPC works, or the endpoint stays pinned by the LB**.

## 19. Port LISTENs Then Vanishes: Snapshot vs. History

A process may open a listener for a few seconds, hit a startup error, and exit; a Windows Service may auto-restart, causing the **PID to change**. Running netstat at 10:00 and `Get-Process` at 10:05 can point to **two completely different processes** due to PID reuse.

### Fields to capture alongside the same timestamp

| Data | Why it is needed |
| --- | --- |
| ISO 8601 timestamp | Align listeners with logs/connection events |
| `LocalAddress:LocalPort` | Confirm binding/IP family |
| `State` and `OwningProcess` | Avoid confusing Listen with Established/TimeWait |
| Process name/path/start time | Distinguish a new process assigned a reused PID |
| Windows Service Name/State/ProcessId | Link Service Control Manager with worker process |
| Application event logs | Distinguish bind failures, crashes, config errors |
| Service restarts/health checks | Distinguish transient listeners from stable ones |
| Remote test in same window | Confirm whether users can connect while listener exists |

A manual, **non-mutating** observation pass:

~~~powershell
Get-Date -Format o
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort 8443 -ErrorAction SilentlyContinue)
$listeners | Select-Object LocalAddress,LocalPort,State,OwningProcess
$listeners | ForEach-Object {
  Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue |
    Select-Object Id,ProcessName,StartTime,Path
}
~~~

Never write tight infinite polling loops on busy servers. To track restarts, use **Event Viewer, Windows Service logs, app logs, or organization-approved diagnostic tooling**. **`StartTime`** may be access-restricted for protected processes; do not escalate privileges merely because one field is unavailable.

### Reading Event Logs within a bounded time window

Reference example (reading capped events within a window):

~~~powershell
$since = (Get-Date).AddMinutes(-30)
Get-WinEvent -FilterHashtable @{ LogName='System'; StartTime=$since } -MaxEvents 100 |
  Select-Object TimeCreated,ProviderName,Id,LevelDisplayName,Message
~~~

Service startup/shutdown/crash entries may live in **System** or **Application**, depending on developer choices and logging policy. Do not associate an arbitrary Event ID with a bind error without verifying source/provider and timestamp. **Do not enable high-volume auditing/logging** on production without security and performance review.

## 20. Distinguishing Service, Process, Worker, and Listener

The relationship is not always **one service → one process → one port**.

~~~mermaid
flowchart TD
  A["Windows Service Control Manager"] --> B["Service A: Running"]
  B --> C["svchost.exe or service process"]
  C --> D["Worker process / child process"]
  D --> E["TCP Listen 0.0.0.0:8443"]
  B --> F["Health report / service state"]
  E --> G["Firewall / client TCP test"]
  G --> H["Real TLS/HTTP/gRPC"]
~~~

A **Running** service may just be a supervisor while a worker opens the socket. One **`svchost.exe`** process can host multiple services. A **reverse proxy** may own the public listener and forward requests to a backend on another internal port. A **kernel HTTP.sys listener** may appear as PID 4 while the URL group/request queue belongs to another application.

### Identifying multiple services sharing one PID

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Sort-Object Name |
  Select-Object Name,DisplayName,State,ProcessId,StartName
~~~

When multiple services share a PID, **never conclude which service owns a socket from the PID alone**; check configuration, service-specific logs, URL/API bindings, HTTP.sys request queues, worker ownership, or deployment docs. Avoid stopping all services in a `svchost` before identifying the owner.

## 21. HTTP.sys, IIS, and URL Routing by Hostname/Path

Suppose a Windows host uses IIS or the HTTP Server API:

~~~text
Internet client
   |
   v
VIP:443 / Firewall / Load balancer
   |
   v
Windows HTTP.sys:443 (possibly PID 4)
   |
   +--> URL group/site A: api.example.test/
   |
   +--> URL group/site B: admin.example.test/
   |
   +--> Worker process/app pool/backend service
~~~

A listener on **0.0.0.0:443** is not enough to show which site serves a request. With HTTPS, **SNI**, TLS certificate bindings, and HTTP **`Host`/`:authority`** can drive routing. For IIS, check site bindings/app pools using appropriate admin tools (if IIS is installed and you have permissions); for HTTP.sys, use `servicestate`, `sslcert`, and URL registrations to find the owner.

Specifically:

- **URLACL** is permission to register a URL prefix, not a DNS record or live listener.
- **HTTP.sys SSL certificate binding** does not verify SAN hostnames or client trust chains.
- Seeing PID 4 on `:443` **does not mean `System` is the application code serving the API**.
- Two sites with different hostnames can share the same `:443` TCP listener without colliding on TCP port in the way beginners assume.
- **HTTP 404/503** can happen after TCP/TLS succeeds; inspect URL routing, request queues, app pools, and backend status.

Each real request must be tied to **hostname, SNI, Host, URL path, listener, request queue, and process owner**. Never delete URLACLs, SSL bindings, or restart HTTP services “to free port 443” without assessing blast radius.

## 22. WSL, Hyper-V, Containers, and NAT Obscure “Port Ownership”

Windows hosts running Docker Desktop, Hyper-V, WSL, port forwarding, or proxies can expose **TCP/8443** to clients even though the final app runs inside a VM/container/Linux namespace.

~~~text
Client: 198.51.100.25:53120
    |
    v
Windows listener or NAT/port proxy :8443
    |
    v
WSL/VM/container network
    |
    v
Application :8080 (inside guest/namespace)
~~~

**A Windows PID** may belong to a proxy/forwarder rather than the HTTP worker. To trace the true owner:

1. Identify which Windows process/socket holds the local port and its service/config owner.
2. Inspect host-to-guest/container port mappings via authorized runtime tools.
3. Identify the real port inside the guest and the application's bind address.
4. Measure TCP connect at each boundary, correlating NAT/forwarding logs and request IDs.
5. Do not turn off WSL/Hyper-V, alter excluded ranges, or delete `portproxy` entries without knowing which workloads depend on them.

If Windows **`portproxy`** is configured, inspect it read-only:

~~~powershell
netsh interface portproxy show all
~~~

**`portproxy` does not cover every form of NAT/container forwarding**; empty output does not prove no port mapping exists via drivers/VFP/WFP, reverse proxies, firewalls, or cloud load balancers.

## 23. Separating TCP, TLS, and Application Steps with curl.exe

Once **`Test-NetConnection -Port 8443`** succeeds, check the application protocol on an authorized endpoint. In Windows PowerShell, call **`curl.exe`** to avoid the PowerShell `curl` alias in older versions:

~~~powershell
curl.exe -v --connect-timeout 5 --max-time 15 https://api.example.test:8443/health
~~~

Examine the output:

- **Connected to ...** confirms only a transport step, not final request success.
- **TLS handshake / SNI / certificate validation** shows whether TLS completed and the client trusted the cert.
- **HTTP status/headers** reveal the response from the application or reverse proxy.
- **HTTP 200** does not automatically guarantee full backend health or a successful gRPC RPC.
- For **gRPC over HTTP/2**, inspect `grpc-status`/trailers or endpoint logs to distinguish failed RPCs from live HTTP/2 connections.

Never use certificate-skipping flags like **`-k`/`--insecure`** as a “TLS fix”. That hides hostname/SAN/trust-chain bugs. To test an authorized IP while preserving URL hostname/SNI:

~~~powershell
curl.exe -v --resolve api.example.test:8443:192.0.2.10 https://api.example.test:8443/health
~~~

**`--resolve`** pins the IP for that exact `host:port` inside curl, preserving the URL hostname for TLS SNI/HTTP Host under normal behavior; it **does not guarantee proxy bypass** or prove the DNS resolver works. If your organization uses a proxy, record proxy state and never bypass policy unilaterally.

## 24. “Connection Refused” Differs from Timeout

Client-side examples:

| Client symptom | Candidate packet-level event | Verification direction |
| --- | --- | --- |
| TCP connect fails **refused** quickly | RST or active reject | Server listener, firewall reject, NAT/proxy |
| TCP connect **times out** | SYN or SYN-ACK not reaching client | Route, DROP firewall, server reachability, return path |
| DNS failure | No valid destination IP yet | Resolver, cache, policy, A/AAAA records |
| TCP connect succeeds, TLS alert | TLS handshake/policy/certificate | SNI, cert/SAN/CA, TLS logs |
| TLS succeeds, HTTP 404 | Wrong Host/path/site binding or missing URL | App/IIS/proxy routes |
| TLS succeeds, HTTP 503 | Upstream/pool/app unavailable | Worker/queue/backend logs |
| HTTP 200 yet RPC fails | `grpc-status`/trailers/deadline | gRPC logs and request trace |

**“Connection refused” does not always come from the target application**: a firewall/LB can actively emit RST. **Timeouts are not always firewall drops**: SYN never leaving the NIC, bad routes, upstream packet loss, or lost return SYN-ACKs all cause timeouts.

A server listener in `LISTEN` state does not rule out **accept queue/SYN backlog saturation**, resource exhaustion, or a process holding a listener without calling `accept()`; check host TCP telemetry, app logs, and packet captures when those symptoms appear.

## 25. Two-Point Packet Capture to Verify Who Receives SYN and Sends RST

When bindings look right yet remote connections fail:

~~~text
C1: client NIC              C2: Windows server NIC
    SYN ------------------------>
    <---------------------- SYN-ACK or RST
    ACK ------------------------>

A firewall / NAT / LB may sit between C1 and C2,
translating addresses/ports or terminating an independent TCP session.
~~~

Some Windows builds support **Wireshark/Npcap, pktmon, or netsh trace**; syntax, drivers, and observable fields vary by OS version and privileges. Follow approved capture procedures with tight time/flow filters—never leave unrestricted full-traffic tracing or unredacted payload capture running indefinitely.

**Evidence to record:** UTC timestamps, pre- and post-NAT client/server IP:port, capture interface, SYN seq, SYN-ACK ack, RST direction, TCP retransmissions, drop counters, and firewall/WFP action logs in the same window. If a proxy terminates TCP, do not expect SYN sequence numbers to match across the proxy.

| Client C1 | Server C2 | Investigation direction |
| --- | --- | --- |
| Emits SYN | No SYN seen | Client path, NAT, firewall, capture/filter |
| Emits SYN | Sees SYN, server emits no SYN-ACK | Listener/backlog/local policy/host capture |
| Emits SYN | Server emits SYN-ACK, client sees none | Return path, stateful firewall, NAT/HA |
| Receives RST with server source IP | Server emitted no RST | Middlebox may be forging RST |
| TCP established | Server returns TLS alert/HTTP error | TLS/HTTP/site/worker/backend |

Do not conclude “the firewall dropped SYN” solely from client and server PCAPs. **Capture misses, NIC offloads, wrong filters, asymmetric routes, and clock skew** can also make packets absent from a file. To pinpoint precisely, add captures/counters on firewall inside/outside or the LB.

## 26. Scenario A — Seeing :8443 When It Is Actually RemotePort

**Context:** A Windows client calls an API at `203.0.113.80:8443`. An administrator runs netstat and sees:

~~~text
TCP 192.0.2.25:53120 203.0.113.80:8443 ESTABLISHED 7420
~~~

The operator says “PID 7420 is occupying port 8443 on the client”, yet the columns show **LocalPort is 53120** and **RemotePort is 8443**. PID 7420 owns an **outbound client socket**.

**Verification:**

~~~powershell
Get-NetTCPConnection -State Established -RemotePort 8443 |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-NetTCPConnection -State Listen -LocalPort 8443
~~~

If the listener query returns no rows, you cannot blame process 7420 for occupying local port 8443. Nor is there any reason to kill process 7420 if it is an authorized running client.

## 27. Scenario B — Service LISTENs Only on Loopback

**Context:** An API on Windows responds cleanly to **`http://127.0.0.1:8080`** locally on the server, yet external users cannot connect to **`192.0.2.10:8080`**.

~~~text
LocalAddress LocalPort State  PID
127.0.0.1    8080      Listen 5200
~~~

**Direct mechanism:** The listener binds only IPv4 loopback, so no TCP endpoint exists directly on the NIC IP. If it sits behind a local reverse proxy on the same host, that **may be intentional**. If the app is supposed to accept direct remote traffic, check the app listen address/config and firewall policy before proposing an appropriate bind IP.

**Do not “fix” by opening the firewall globally**: a firewall cannot make a loopback socket bind to a NIC. Acceptance testing must run from **another machine**, not just locally on the server.

## 28. Scenario C — Windows Service Running Yet No Listener

**Context:** Service **`ExampleApiSvc`** is Running. However:

~~~text
Get-Service ExampleApiSvc      -> Running
Get-NetTCPConnection -LocalPort 8443 -State Listen -> no results
Application log: bind failed, address not available
~~~

**Reasonable hypothesis:** The service controller or supervisor is alive, yet the worker failed to create a listener; the configured bind IP may have changed after renumbering, the service hit an initialization error, or the app uses another port. Inspect **`Win32_Service.ProcessId`, worker processes, config, event logs, and address bindings**.

**Insufficient basis to claim:** firewall blocks TCP. If no socket exists, adding an allow rule will not make the program listen. Do not restart endlessly “to retry” when the root cause is a missing IP.

## 29. Scenario D — Port 443 Belongs to PID 4; Which Application Actually Serves?

**Context:** `Get-NetTCPConnection` shows `0.0.0.0:443 LISTEN`, `OwningProcess=4`. Operations wants to kill PID 4, thinking it stole the new API's port.

**Analysis:** PID 4 normally represents **System/kernel networking**. When HTTP.sys owns the listener, inspect **URL groups, request queues, certificate bindings, and web/application services**:

~~~powershell
netsh http show servicestate
netsh http show urlacl
netsh http show sslcert
~~~

**Never kill PID 4** or delete URLACLs. If a new API intends to bind directly to a port already owned by HTTP.sys, resolve the **site/URL registration/port ownership** architecturally per design instead of fighting the kernel.

## 30. Scenario E — svchost.exe Hosts Multiple Windows Services

**Context:** netstat shows PID 3200 LISTENing on port 5357. `Get-Process` shows **`svchost`**; `tasklist /svc` lists several services under that PID.

**Interpretation:** Knowing the PID **does not identify which child service** registered the endpoint. Check service configurations, event logs, request queues, or Windows component documentation. Stopping an arbitrary service may fail to release the socket or disrupt unrelated services.

**Verification:** Confirm TCP vs. UDP, bound IP, mapping to expected Windows components, active service registrations, and remote/client usage. If the endpoint belongs to a legitimate system service, an “unfamiliar port” is not automatically a fault or malware.

## 31. Scenario F — Wildcard Bind Collides with a Specific Address

**Context:** Program A already LISTENs at **`192.0.2.10:8443`**. Program B starts configured to bind **`0.0.0.0:8443`** and fails with **`WSAEADDRINUSE (10048)`**.

**Candidate mechanism:** B wants an IPv4 wildcard bind whose scope overlaps the IP already owned by A on the same TCP port. This is a socket-binding issue, not multiple Established client rows sharing local 8443.

**Checks required:** Addresses/ports of both processes, OS socket options/exclusive bindings, which app is the intended public listener, and which belongs behind a reverse proxy. If two apps must share an HTTPS port by hostname, consider an engineered **L7 proxy/IIS HTTP.sys routing** setup rather than assuming each hostname gets its own independent TCP listener on the same IP:port.

## 32. Scenario G — No Listener Yet Port Is Excluded

**Context:** An app gets **`WSAEACCES (10013)`** when binding TCP/50000. `Get-NetTCPConnection` shows no listener on that local port; `netsh excludedportrange` shows port 50000 falls inside an excluded range.

**Observation:** The port exclusion is a credible candidate for the bind restriction; still check **permissions, OS feature owner, protocol, address family**, and verbatim error text. An exclusion is not proof that a process is actively listening on that port.

**Safe action:** Identify who created the reservation (Hyper-V, WSL, container/NAT, or policy), choose an approved port per design, and plan changes carefully. Never run commands to wipe excluded ranges or shrink dynamic port ranges haphazardly.

## 33. Scenario H — QUIC/UDP Service Checked Only via TCP

**Context:** An application serves HTTP/3 over UDP/443. An administrator runs:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 443
~~~

Sees nothing, and declares “port 443 is closed”. Yet:

~~~powershell
Get-NetUDPEndpoint -LocalPort 443
~~~

Shows a bound UDP endpoint.

**Valid conclusion:** Identify that the service uses **QUIC/UDP**, and do not use TCP listener state to verify it. A UDP endpoint existing still does not prove QUIC handshake, routes, firewalls, TLS-over-QUIC, and HTTP/3 succeed. Use protocol-appropriate tests and endpoint logs.

## 34. Scenario I — IPv4 Works, IPv6 Connection Fails

**Context:** An FQDN has both A and AAAA records. A Windows app binds **`192.0.2.10:8443`** (IPv4-specific) with no matching IPv6 listener; IPv4 clients work while IPv6 clients time out or get refused depending on path.

**Verification:** `Resolve-DnsName` A/AAAA, `Get-NetTCPConnection` local IPv4/IPv6, IPv6 routes/neighbors/firewalls, and real IPv6 TCP probes. If a **`::`** listener appears, verify dual-mode and `IPv6Only` settings rather than assuming it accepts IPv4.

**Fix only if matching design:** Have the app bind an IPv6 address or dual-stack listener, ensure valid IPv6 firewalls/routes/AAAA, and ensure TLS certificates match the hostname. Do not delete AAAA by guesswork when clients need dual-stack.

## 35. Scenario J — Listener Right, Firewall Blocks Remote Inbound

**Context:** Server S has **`0.0.0.0:8443 LISTEN PID 7420`**, and loopback TCP connect succeeds; Client C on another subnet times out. Host firewall/WFP policy allows only internal admin subnets.

**Correlation:**

~~~text
S: Get-NetTCPConnection LISTEN on right local IP/port
S: Test-NetConnection 127.0.0.1:8443 succeeds
C: Test-NetConnection 192.0.2.10:8443 fails
S/WFP: inbound policy/counter/drop event matches source C
~~~

**Candidate mechanism:** Source-specific inbound filtering, not a missing app listener. To prove accurately, correlate **SYN at C, SYN arriving at NIC S, and WFP/firewall action logs**. If SYN never arrives at S, investigate routes/LB/network ACLs ahead of the host firewall. Do not disable the firewall instead of adjusting the approved rule scope.

## 36. Scenario K — Many TIME_WAIT Entries While Server Port Still LISTENs

**Context:** A Windows host shows 20,000 `TimeWait` entries, and an API client intermittently logs “socket address/port unavailable”. An operator wants to kill the process LISTENing on TCP/443.

**Analysis:** `TIME_WAIT` may stem from **outbound ephemeral connections**, especially high short-lived connection/retry churn; it does not mean the TCP/443 server listener consumed 20,000 ports. Inspect **local ephemeral ranges, unique local ports, remote tuples, per-process connection churn, retry pools, and Winsock errors**.

**Evidence required to declare exhaustion:** Connect/bind failures at the exact time, the owning process, socket/port pressure, and allocation policies; high `TimeWait` counts alone are insufficient. Candidate fixes are **connection pooling/keep-alive**, taming retry storms, or tuning egress architecture—not killing the wrong HTTPS listener process.

## 37. Scenario L — Reverse Proxy/WSL Owns the Port, Backend Listens Elsewhere

**Context:** Clients hit Windows `:8443`, and `Get-NetTCPConnection` points to a proxy process. The real app inside a Linux guest listens on `:8080` and occasionally fails to receive requests.

**Workflow:** Identify Windows listener and owner → proxy/portproxy/container mapping → guest IP/port/listener → upstream captures/logs → app health. TCP connect to Windows `:8443` can succeed even when upstream backend `:8080` is down, because the proxy accepts the connection and returns HTTP 502.

**Do not conclude** the Windows proxy PID is the backend worker; never delete port forwarding if it intentionally serves other workloads.

## 38. Scenario M — TCP Connect Succeeds Yet TLS/HTTP Fails

**Context:** `Test-NetConnection` reports **`TcpTestSucceeded=True`** and the server LISTENs properly on `:8443`, yet `curl.exe` reports **certificate hostname mismatch** or HTTP 404.

**Analysis:** This is not evidence of a blocked TCP port. For TLS: check SNI, URL hostname, SAN, CA trust, actual certificate, and TLS policy. For HTTP 404: check `Host`/`:authority`, site bindings, URL/path, proxy routes, and backend. For gRPC: check status/trailers/deadlines even though the HTTP/2 connection is live.

**Pitfall:** Putting an IP directly in HTTPS URLs alters hostname/SNI and may hit a different cert. `curl --resolve` keeping the URL hostname is usually better when isolating DNS from TLS hostname verification, if proxy policy allows.

## 39. Scenario N — Process Restarts and PID Gets Reused

**Context:** An app listener on `:8443` exists in a 10:00 snapshot, disappears at 10:01, and reappears under a different PID at 10:02. Later, the old PID is assigned by the OS to an unrelated process.

**Candidate mechanism:** Worker crash/restart, health supervisor, service recovery, or deployment rollout. Always correlate **PID + process start time + path + service + logs + timestamps**. Never issue a kill command based on a PID copied from an old ticket.

**Decisive evidence:** Process lifecycle, crash/bind errors, app health, and listener presence at the exact time clients failed; never use a post-recovery snapshot to deny that the listener vanished during the incident.

## 40. Ordered Diagnostic Checklist

~~~mermaid
flowchart TD
  A["Port error / cannot connect to Windows service"] --> B["Identify DNS, real IP, TCP/UDP, source, and timestamp"]
  B --> C["Get-NetTCPConnection / Get-NetUDPEndpoint"]
  C --> D{"Endpoint exists on right address and port?"}
  D -->|No| E["App/service state, startup/bind logs, exclusions"]
  D -->|Yes| F["OwningProcess → process/service/HTTP.sys"]
  F --> G["Compare loopback vs NIC IP vs remote client"]
  G --> H{"Remote TCP connects?"}
  H -->|No| I["Firewall/WFP, route/NAT/LB, two-point SYN/ACK capture"]
  H -->|Yes| J["TLS certificate/SNI, HTTP Host, backend/gRPC"]
  E --> K["Document conclusion and evidence level"]
  I --> K
  J --> K
  K --> L["Minimal fix, approval, rollback, acceptance verification"]
~~~

Workflow:

1. **Confirm symptom:** Who fails, from where, TCP or UDP, FQDN and port, verbatim error message, timestamp.
2. **Determine real IP:** DNS A/AAAA, client IPv4/IPv6 choice, proxy/VIP/forwarding, source subnet.
3. **Check interfaces and routes:** Is the server IP still assigned? Does the client have a route to the server/NAT/Load Balancer?
4. **Inspect sockets by protocol:** TCP Listen via `Get-NetTCPConnection`; UDP via `Get-NetUDPEndpoint`—never confuse `LocalPort` and `RemotePort`.
5. **Inspect binding scope:** Loopback, wildcard, specific IP, IPv4/IPv6, actual address family.
6. **Trace `OwningProcess`:** PID, process name/path/start time, `Win32_Service`/`tasklist /svc`; distinguish PID 4 HTTP.sys.
7. **Inspect startup logs and port allocations:** WSA codes, bind config, excluded ranges, dynamic port settings if relevant.
8. **Test from three vantages:** Loopback and NIC IP from the server itself, then remote TCP from the affected client. Record sources.
9. **Inspect firewalls/path:** Active rules, address/program filters, WFP/third-party policies, NAT mappings, LB, and two-point SYN/ACK.
10. **Verify application:** cURL/TLS hostname/SNI, HTTP/gRPC, request ID, upstream/backend logs.
11. **Check recent changes:** Service restarts, deployments, listener PID/time, cert renewals, firewall/GPO, port reservations.
12. **Conclude & accept:** State direct mechanism and root cause if proven; change only with approval, rollback, and retest from the failing source.

### Symptom-to-Probe Lookup Table

| Symptom | First observation tool | Follow-up evidence |
| --- | --- | --- |
| “Port already in use” | `Get-NetTCPConnection` local port, `Get-NetUDPEndpoint` | PID/process, bind address, error 10048 |
| “Access denied bind” | `Get-NetTCPConnection`, `excludedportrange` | 10013 logs, reservation owner, policy |
| Service Running yet no port | `Get-Service`, `Win32_Service`, app logs | Worker state, listener snapshot, bind IP |
| Only localhost works | `Get-NetTCPConnection` `LocalAddress` | NIC/loopback binding, remote firewall |
| Only IPv6 fails | `Resolve-DnsName` AAAA, listeners, `Test-NetConnection` | IPv6 route/firewall/ND, dual-mode |
| TCP/443 succeeds, HTTPS fails | `curl.exe -v` | SNI/cert/HTTP Host, HTTP.sys bindings |
| PID 4 on TCP/443 | `netsh http show servicestate` | URL groups, IIS/worker/service |
| Many `TIME_WAIT` entries | `Get-NetTCPConnection` grouped by State | Ephemeral range, churn/retries, errors |
| Only remote source B fails | `Test-NetConnection` on B, firewall rules | WFP/source-scope, route/NAT, packet capture |
| UDP app shows no “Listen” | `Get-NetUDPEndpoint` | UDP datagrams/filters, app read logs |
| Host port mapped into VM | `netsh portproxy`, runtime mapping | Guest listener, upstream status |

## 41. Non-Mutating Quick Capture Command Template

On a **Windows server** with read permissions, adjust the port to match the real service:

~~~powershell
$servicePort = 8443
Get-Date -Format o

# TCP listeners on exact local port and PID
$tcpListeners = @(Get-NetTCPConnection -State Listen -LocalPort $servicePort -ErrorAction SilentlyContinue)
$tcpListeners |
  Format-Table LocalAddress,LocalPort,State,OwningProcess -AutoSize

# UDP endpoints on the same port number (if the service uses UDP)
Get-NetUDPEndpoint -LocalPort $servicePort -ErrorAction SilentlyContinue |
  Format-Table LocalAddress,LocalPort,OwningProcess -AutoSize

# Processes owning TCP listeners, read-only
$tcpListeners |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object {
    Get-Process -Id $_ -ErrorAction SilentlyContinue |
      Select-Object Id,ProcessName,StartTime
  }
~~~

**Do not turn empty output into “port is definitely not serving users”.** It may be a UDP service, hosted on an LB/proxy, running in a VM, transient in another window, or hidden in a different compartment. When errors occur, record why and continue checking owner/path.

To inspect details of **a specific PID just observed**:

~~~powershell
$ownerPid = 7420
Get-CimInstance Win32_Process -Filter "ProcessId = $ownerPid" |
  Select-Object ProcessId,Name,ExecutablePath
Get-CimInstance Win32_Service -Filter "ProcessId = $ownerPid" |
  Select-Object Name,DisplayName,State,ProcessId
~~~

Capture `CommandLine` only when truly needed and permitted by policy, as it may expose secrets. A service may spawn child workers; direct PID mapping alone is not always complete.

## 42. Misconceptions to Correct Before Touching Ports

| Misconception | Truth to verify |
| --- | --- |
| “Netstat shows `:443`, so the app listens locally on `:443`.” | Inspect **Local Address vs. Foreign Address** and State |
| “ESTABLISHED means the server can accept new connections.” | It only proves that session exists; the listener may already be gone |
| “TIME_WAIT means a process is holding the port.” | Part of TCP teardown, not a listener |
| “No TCP LISTEN means the UDP service is dead.” | UDP uses `Get-NetUDPEndpoint` |
| “Windows Service Running means the port is open.” | Verify socket and app startup logs |
| “PID 4 must be killed to free the port.” | Kernel/HTTP.sys; find the URL group/service owner |
| “svchost runs only one service.” | One PID can host multiple services |
| “0.0.0.0 means anyone on the Internet can connect.” | IPv4 wildcard bind does not bypass firewalls/routes/NAT |
| “127.0.0.1:8080 works so other machines should reach it.” | Loopback does not bind remote NICs directly |
| “:: always serves both IPv4 and IPv6.” | Verify dual-mode/`IPv6Only` and actual connections |
| “An excluded range means another process is listening.” | Reservation/exclusion differs from socket ownership |
| “Port 53 can only belong to one process.” | Distinguish TCP/UDP, bound IP, and socket policy |
| “Many local `:8443` rows mean a port conflict.” | One server port can hold many established connections |
| “`Get-NetTCPConnection` misses the port, so the firewall blocks it.” | The listener may not even exist yet; read process/config |
| “An ALLOW port 8443 rule means everyone can reach it.” | Rules also have profile/address/program/service/path scopes |
| “`TcpTestSucceeded=True` means HTTPS works.” | TLS cert/SNI/HTTP/gRPC can still fail |
| “Connection refused must come from the server app.” | A middlebox can actively send RST |
| “TCP timeout must be Windows Firewall.” | Could be routes, return SYN-ACK, LB, or server |
| “Unreadable process path means malware.” | Permissions/protected processes can restrict access |
| “The PID in an old ticket is still the same process.” | PIDs are reused; verify `StartTime` |
| “Checking Docker/WSL ports only needs host netstat.” | Port forwarding/proxies/guests add another layer |
| “Opening the firewall to test is harmless.” | Exposes attack surface; keep changes scoped and approved |

## 43. Safe Changes and Acceptance Verification

| Potential change | When justified | Risk if done recklessly |
| --- | --- | --- |
| Fix app bind IP/port | Socket missing or wrong scope vs. design | Breaks reachability for proxies or peer services |
| Adjust service dependency/worker | App logs confirm startup failure | Restart chains disrupting healthy sessions |
| Adjust HTTP.sys/IIS bindings | Verified URL group/SSL/site mapping conflict | Breaks multiple sites sharing the port |
| Change application port | Port genuinely owned by another service and architecture allows | Client configs, firewalls, monitors, and LBs must update |
| Fix firewall/WFP rule | Exact SYN/source/port proven blocked unintentionally | Overly broad exposure violating security controls |
| Fix NAT/portproxy/guest forwarding | Host listener healthy while upstream mapping is wrong | Affects other containers/VMs and connection state |
| Fix IPv4/IPv6 bind/routing | One family lacks endpoint/route where dual-stack is required | Alters traffic selection and ACLs |
| Tune connection pool/retries | Client ephemeral churn/exhaustion proven | Shifts throughput/timeouts; may overload backends |
| Update port reservation owner | Excluded range causes bind failure and owner approves | Breaks Hyper-V/WSL/containers |

**Never run `Stop-Process -Force`, `taskkill /F`, `Restart-Service`, `Set-NetFirewallRule`, `netsh delete`, registry/TCP timer edits, or reboots as your first diagnostic step.** Those are **state-mutating actions** that disrupt users and destroy evidence. When emergency mitigation is needed, define blast radius, owner, approval, rollback, and notifications.

Acceptance testing must cover:

1. Listener matches **protocol, LocalAddress, LocalPort, PID/process/service** and stays stable across intended restarts.
2. Connections from **the previously failing source** to real IP/port succeed for relevant IPv4/IPv6 families.
3. Firewalls/routes/NAT/LBs enforce intended scope without over-permissive rules.
4. TLS handshake, SNI/SAN/certificate, and HTTP/gRPC responses succeed.
5. Bind/connect/timeout errors, listener churn, and service restarts drop to target levels.
6. If proxies/VMs/containers are involved, verify both frontend port and upstream backend port.
7. Cross-check multiple clients/regions with identical configs and return paths; retain a rollback trigger if issues recur.

## 44. Socket and Owner Investigation Report Template

~~~text
Incident ID, investigator, and ISO 8601 timestamp:
Symptoms, failing source, count of affected users/hosts:
FQDN, A/AAAA, real destination IP, TCP/UDP transport, port:
Client source IP:port, proxy/VPN/ISP/region:
Server IPs/NICs, OS build, IPv4/IPv6, route/VIP/LB:
Expected app listener IP/port and deployment configuration:
Get-NetTCPConnection State/LocalAddress/LocalPort:
Get-NetUDPEndpoint LocalAddress/LocalPort if UDP:
netstat cross-check and Local vs. Foreign Address:
OwningProcess PID, process name/path/start time:
Win32_Service Name/State/ProcessId/service account:
If PID 4: HTTP.sys servicestate, URL group/request queue:
HTTP.sys URLACL/SSL binding if relevant:
If svchost: shared-PID services and verified owner:
If VM/container/WSL: port forwarding/NAT mapping:
Local bind error WSA code and full application logs:
Dynamic/ephemeral port range, excluded ranges if needed:
Windows firewall active profile, rule filters/owner:
Loopback, local NIC, remote source test results:
Client DNS/connect/TLS/HTTP/gRPC outputs:
Capture C1/C2 TCP SYN/SYN-ACK/RST, translated tuple:
Capture quality/time sync/WFP/firewall counters:
App/worker health, restarts, HTTP request ID:
Healthy vs. failing client controls, IPv4/IPv6:
Direct mechanism, disproven alternatives, confidence level:
Root cause and change history if verified:
Change approval/impact/rollback/owner:
Acceptance verification from failing source and monitoring window:
~~~

### Example conclusion with insufficient evidence

> “Windows server S has Windows Service `ExampleApiSvc` in Running state, yet at 10:20 no local TCP listener on 8443 appears in `Get-NetTCPConnection`. App startup/bind logs and worker IP/port configuration have not yet been verified. We cannot conclude the firewall is causing the failure; verify the worker process, bind address, and WSA error before altering network policy.”

### Example conclusion with verified mechanism

> “From 10:20–10:23, API PID 7420 LISTENs solely on `127.0.0.1:8080`. Local loopback testing succeeds; `Test-NetConnection` from client C to `192.0.2.10:8080` fails. Deployment configuration confirms the backend is designed only for a local reverse proxy on 8080, while public HTTPS must enter through the proxy on `:443`. The direct mechanism of the failed attempt is the client connecting to the wrong endpoint `:8080`. Do not open the firewall or change the app bind; update the client URL/port per approved architecture.”

### Example evidence-based host firewall conclusion

> “Server S LISTENed on `0.0.0.0:8443` under PID 7420 throughout the measurement window; SYN from C was recorded on NIC S alongside matching WFP drop events for source/destination/port/policy at the same timestamp. TCP from the admin subnet still succeeds, while subnet C is blocked by an inbound rule with a narrower source scope. The direct mechanism is host firewall policy blocking flows from C. Root cause of the rule/GPO change requires reviewing change history; propose only an approved source-scope adjustment.”

**A strong report separates “observed” from “proven mechanism” and “root cause”.** Never label something malware, a firewall block, or an app bug solely from an unfamiliar process name, high port number, or empty command output.

## 45. Self-Practice Exercises and Suggested Answers

### Exercise 1 — LocalPort or RemotePort?

Netstat on a client prints **192.0.2.25:53120 → 203.0.113.80:8443 ESTABLISHED PID 7420**. Is PID 7420 LISTENing locally on `:8443`?

**Hint:** No. `8443` is **`RemotePort`** of a client connection; local port is `53120`. Look for **`State Listen + LocalPort=8443`** to claim a local `:8443` listener.

### Exercise 2 — Multiple ESTABLISHED rows on the same local port

A server shows 500 `ESTABLISHED` rows with `LocalPort=8443` and varying `RemotePort`s. Are 500 processes fighting over the port?

**Hint:** No. One listener can serve many established connections with distinct remote tuples. Check distinct `OwningProcess` and `State` values.

### Exercise 3 — Does UDP have LISTEN?

An app uses UDP/5353; `Get-NetTCPConnection -State Listen -LocalPort 5353` is empty. Is the service definitely down?

**Hint:** No. Use **`Get-NetUDPEndpoint -LocalPort 5353`**, `netstat -ano -p udp`, and UDP probes/app logs. UDP has no TCP Listen state.

### Exercise 4 — Service Running yet port empty

`Get-Service ExampleApiSvc` reports Running, while `Get-NetTCPConnection -LocalPort 8443 -State Listen` returns nothing. Next investigative steps?

**Hint:** Inspect `Win32_Service.ProcessId`/workers, startup/bind errors, app IP/port config, HTTP.sys/proxies, and process restarts. Service Running does not guarantee a listener.

### Exercise 5 — Tracing a PID

`Get-NetTCPConnection` shows `OwningProcess=7420`. Give two PowerShell commands to identify the process and any Windows Services sharing that PID.

**Hint:** **`Get-Process -Id 7420`** and **`Get-CimInstance Win32_Service -Filter "ProcessId = 7420"`**; also check `StartTime`/`Path` when permitted.

### Exercise 6 — Why not assign $PID?

In PowerShell, why should you use `$ownerPid` instead of `$PID=7420`?

**Hint:** `$PID` is an automatic variable for the current PowerShell session; use your own variable name to hold the socket's PID.

### Exercise 7 — PID 4/System

Windows reports the TCP/443 listener belongs to PID 4. Should you run `Stop-Process -Id 4 -Force` so the new app can bind the port?

**Hint:** Absolutely not. Inspect `HTTP.sys servicestate`, URL groups, IIS/web workers, and port ownership. PID 4 is System/kernel.

### Exercise 8 — Is a URLACL a listener?

`netsh http show urlacl` lists a reservation for `https://api.example.test:443/`. Can you confirm an app is LISTENing on 443?

**Hint:** No. URLACL shows URL prefix registration permissions, not an active listening socket. Check `Get-NetTCPConnection` and `HTTP.sys servicestate`.

### Exercise 9 — Does an SSL binding guarantee TLS trust?

`netsh http show sslcert` shows a certificate binding on port 443. Does that prove the certificate SAN matches the hostname and clients trust it?

**Hint:** No. Measure a real TLS handshake and check SNI, SAN, validity, chain, and trust stores.

### Exercise 10 — Loopback listener

An app LISTENs only on `127.0.0.1:8080`. Local tests on the server pass, while an external laptop connecting to `192.0.2.10:8080` fails. Is Windows Firewall definitely blocking it?

**Hint:** Not yet. The listener is bound only to loopback and does not serve the NIC IP directly. This may be intentional if only a local reverse proxy is meant to connect.

### Exercise 11 — IPv4 wildcard and dual-stack

`Get-NetTCPConnection` shows `0.0.0.0:8443 LISTEN`. Can you conclude IPv6 `2001:db8:20::10:8443` also accepts connections?

**Hint:** No. That is an IPv4 wildcard; verify IPv6 listeners and remote IPv6 tests with matching firewalls/routes.

### Exercise 12 — IPv6 wildcard

A listener has `LocalAddress ::` on port 8443. Can you assume it accepts IPv4 connections?

**Hint:** No. Dual-mode/`IPv6Only` socket settings and framework behavior govern this; test IPv4 and IPv6 explicitly and check configuration.

### Exercise 13 — TCP 53 and UDP 53

A server has a UDP/53 endpoint and a TCP/53 listener owned by two different processes. Is this necessarily a port conflict?

**Hint:** No. TCP and UDP are separate transports; some DNS setups intentionally use both.

### Exercise 14 — Excluded port with no listener

`Get-NetTCPConnection` shows no TCP/50000, yet `netsh excludedportrange` includes 50000 and the app fails bind with `WSAEACCES`. What distinction must you make?

**Hint:** Reservation/exclusion differs from a process holding a listener. Check the excluded range's owner, Windows feature/policy, address family, and bind error before changing anything.

### Exercise 15 — WSAEADDRINUSE

Program A LISTENs on `192.0.2.10:8443`, while Program B tries to bind `0.0.0.0:8443` and hits `10048`. Why can they collide?

**Hint:** The IPv4 wildcard scope overlaps the specific IP already bound by A on the same TCP port, depending on socket policy. Verify owners and architecture rather than killing A immediately.

### Exercise 16 — TIME_WAIT

A client host has 10,000 `TIME_WAIT` rows and some outbound requests fail to connect. Can you declare ephemeral port exhaustion yet?

**Hint:** Not yet. Check Winsock errors, local ephemeral range, unique local ports, per-process connection churn, retries/pooling, NAT/SNAT, and timestamps.

### Exercise 17 — Listener still Listen with firewall suspected

Server LISTENs on `:8443`, localhost connect succeeds, remote client times out. Can you immediately assert Windows Firewall DROPped it?

**Hint:** Not yet. Capture SYN at client/server, check routes, NAT/LB, and WFP/firewall rules/actions for the exact tuple; SYN may be lost before reaching the server.

### Exercise 18 — TCP connects, TLS fails

`Test-NetConnection` shows `TcpTestSucceeded=True`, yet `curl.exe` reports certificate SAN mismatch. Should you adjust the port or the certificate?

**Hint:** The fault is past TCP; inspect URL hostname, SNI, actual certificate, SAN/chain, and TLS endpoint/proxy. Never open firewalls or disable TLS verification as a solution.

### Exercise 19 — HTTP 503 while TCP is live

`Get-NetTCPConnection` shows `Established` and `curl.exe` gets HTTP 503. Can you say the port is closed?

**Hint:** No. TCP succeeded; inspect HTTP.sys/IIS/proxy/backend logs, request queues, worker health, and upstream status.

### Exercise 20 — Reverse proxy on a Windows host

Public TCP/443 is owned by a proxy while the backend process LISTENs on `127.0.0.1:8080`. Users report HTTP 502. Which process do you inspect?

**Hint:** Inspect **both proxy and backend**, correlating request IDs, upstream connect attempts, and worker health. Port 443 listening cleanly does not guarantee backend 8080 works.

### Exercise 21 — Reassigned PID

An old ticket noted PID 7420 as the API app. Today `Get-Process -Id 7420` returns a different process. Should you stop PID 7420?

**Hint:** No. PIDs are reused; take a fresh snapshot, verify path/start time, service mapping, and failure timestamps.

### Exercise 22 — Never rely solely on netstat findstr

Why can `netstat -ano | findstr ":443"` return many lines unrelated to a local listener?

**Hint:** String matching hits both Local and Foreign addresses, both TCP and UDP, and every connection state. Filter by protocol, `LocalPort`, `State`, and PID using cmdlets whenever possible.

### Exercise 23 — Different test sources

`Test-NetConnection` on the server to its own NIC IP succeeds, while a laptop on another VLAN times out. Does the server-local test rule out firewalls/NAT along the laptop's path?

**Hint:** No. A local NIC test may never traverse the physical path from the laptop; test from the failing source and compare SYN/ACK/counters.

### Exercise 24 — Windows container/WSL

On the host, `portproxy :8443` forwards to guest `:8080`, and host `Get-NetTCPConnection` shows the proxy PID. The backend inside the guest times out. Where should you inspect?

**Hint:** Check host→guest mapping, guest IP/port/bind, TCP captures/logs at each boundary, and request IDs. Never equate the Windows proxy PID with the backend owner.

### Exercise 25 — Writing an evidence-based conclusion

At 10:15 Windows Service is Running, no listener exists on `:8443`, app logs record `WSAEADDRNOTAVAIL` for `192.0.2.99:8443`, and `Get-NetIPAddress` does not contain `192.0.2.99`. Write the conclusion and next action.

**Hint:** During the measurement window, the app could not bind a configured IP **that does not exist on the host**, so no listener was created; compare post-deployment config/addresses, fix the binding per approved design, then retest remote TCP/TLS/HTTP. Do not blame the firewall since no socket exists.

## Key Takeaway

**Identifying sockets and ports on Windows requires matching exact protocol, `LocalAddress`, `LocalPort`, `State`, `OwningProcess`, and timestamp.** TCP **LISTEN** differs from TCP **ESTABLISHED/TIME_WAIT**; UDP has endpoints but **no TCP Listen state**. Use **`Get-NetTCPConnection`**, **`Get-NetUDPEndpoint`**, **`netstat -ano/-abno`**, **`Get-Process`**, **`Win32_Service`**, and **`tasklist /svc`** to trace ownership; watch out for PID 4/HTTP.sys, multi-service `svchost`, proxies, WSL/containers, and PID reuse. A loopback-bound port does not directly serve external NICs; an IPv4 wildcard does not prove IPv6; an excluded port range is not itself a running listener. **A listener existing does not prove inbound firewalls permit traffic, and TCP connect succeeding does not prove TLS/HTTP/gRPC succeed.** Always test from the failing source, correlate DNS/routes, SYN/SYN-ACK, policies, and app logs, then apply only an approved fix for the proven mechanism with rollback and end-to-end acceptance verification.
