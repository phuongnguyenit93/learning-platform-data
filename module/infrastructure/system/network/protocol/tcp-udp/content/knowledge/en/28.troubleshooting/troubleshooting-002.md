# Connect Timeout, Unanswered SYN, and Filtered Paths

When a TCP client calls `connect()`, waits for a long time, and then times out, it usually means the TCP handshake did not complete within the deadline allowed by the operating system or application. A common cause is that the client sends a SYN but receives neither a SYN-ACK nor an RST. However, merely seeing "connect timeout" is not enough to conclude that the server is off, the port is closed, or a firewall is blocking it: packets may be lost on the outbound path, the return path, silently filtered, routed incorrectly, dropped due to missing NAT state, or the server may lack resources to respond.

Diagnosis requires pinpointing exactly where the TCP handshake stops. Capturing packets on the client and server, checking routes for the exact source/destination addresses, inspecting socket states, and cross-checking firewall/NAT help distinguish these cases. Ping or traceroute results are only clues; the decisive test remains a TCP connection to the exact address, port, and network path used by the application.

## 1. How Does TCP Connect Work?

TCP establishes a connection via a three-way handshake:

~~~text
Client                                      Server
  |                                           |
  |--------------- SYN --------------------->|
  |                                           |
  |<-------------- SYN-ACK ------------------|
  |                                           |
  |--------------- ACK --------------------->|
  |                                           |
  |          Connection established           |
~~~

- **SYN:** the client requests to initiate a connection and sends its initial sequence number.
- **SYN-ACK:** the server accepts the request at the TCP layer and replies with its own sequence number along with an ACK for the SYN.
- **ACK:** the client acknowledges the SYN-ACK; the handshake completes.

After the handshake, both endpoints can exchange data. If the application uses TLS, the TLS handshake and certificate verification take place after TCP has connected, so a successful TCP connect does not prove that TLS or HTTP is working.

When the client receives no matching response, the kernel may retransmit the SYN on a backoff schedule. If the retry limit or deadline expires, `connect()` returns an error. The timeout duration depends on the operating system, TCP configuration, and any deadline set by the application.

## 2. Distinguishing Timeout, Connection Refused, and Unreachable

Different connection errors generally carry different meanings:

| Result | Common symptom | Initial interpretation |
|---|---|---|
| Connect timeout | SYN is retransmitted with no response completing the handshake before deadline | Packets or replies may be dropped, filtered, missing route, or endpoint unresponsive |
| Connection refused | Receives TCP RST or equivalent error | Endpoint/middlebox actively rejects; usually no listener or firewall uses REJECT |
| Network unreachable | Route/network unreachable error, sometimes with ICMP unreachable | Host or router lacks a matching path, or a policy rejects it |
| Host unreachable | Host unreachable error or ICMP reporting host cannot be reached | Neighbor resolution, route, or network to the host has an issue |
| Permission denied | Local permission or policy error | Socket/application is blocked by local machine policy from creating the connection |
| TLS/HTTP error after connect | TCP handshake has completed | Investigate TLS, proxy, or application rather than the SYN path |

**RST is different from a timeout.** When a port has no listener and the operating system receives a SYN, it usually returns an RST to reject quickly. If a firewall uses DROP, the packet is silently discarded and the client usually keeps retransmitting SYN until timeout. A firewall can also use REJECT to return an RST or ICMP error, so an RST does not necessarily come from the server process.

Do not map every error to a generic "server down" message. Preserving the OS error code, selected IP address, port, and timestamp helps narrow the issue down much faster.

## 3. Unanswered SYN Can Have Many Causes

If the client sends a SYN and sees no SYN-ACK or RST, the main possibilities include:

1. The SYN never leaves the client due to routing, policy, or a local error.
2. The SYN leaves the client but is dropped along the path.
3. The SYN reaches the server, but the host firewall or security policy drops it.
4. The server receives the SYN, but the TCP stack cannot process or respond in time.
5. The server sends SYN-ACK, but the packet is dropped on the return path.
6. The SYN-ACK reaches the client, but the client does not accept it due to a mismatched tuple, state, or policy.
7. NAT/load balancer lacks a valid mapping/state or selects an unhealthy backend.

An unanswered SYN indicates that the handshake has not progressed; it does not by itself identify which device caused the problem.

~~~mermaid
flowchart TD
    A["Client calls connect()"] --> B["Client sends SYN"]
    B --> C{"Does server/target receive SYN?"}
    C -->|No| D["Check route, ACL, firewall, NAT, and network path"]
    C -->|Yes| E{"Does server send SYN-ACK or RST?"}
    E -->|No| F["Check listener, host firewall, backlog, server load"]
    E -->|SYN-ACK| G{"Does client receive SYN-ACK?"}
    E -->|RST| H["Connection rejected: listener or REJECT"]
    G -->|No| I["Check return route, NAT state, and ACL"]
    G -->|Yes| J["Check final ACK and socket state"]
    J --> K["TCP established; investigate TLS/application if still failing"]
~~~

## 4. Capturing Packets on the Client: Is SYN Actually Sent?

On Linux, capture packets for the exact address and port:

~~~bash
sudo tcpdump -ni any -nn -tttt -vv 'tcp and host 203.0.113.20 and port 443'
~~~

Replace the address and port with the endpoint under investigation. The `any` interface captures across matching Linux interfaces; on other operating systems, select a specific interface.

Filter only for the initial SYN (SYN set, ACK unset):

~~~bash
sudo tcpdump -ni any -nn 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

The output may show:

- No SYN: the application may not have called connect yet, DNS has not finished resolving, a different route/interface was chosen, or you captured on the wrong interface.
- Repeated SYNs for the same tuple: the client is retransmitting because no valid reply was received.
- Returning RST: the connection was actively rejected.
- Returning SYN-ACK with no ACK: check the client stack, local firewall, packet tuple, and capture setup.
- Complete SYN, SYN-ACK, ACK: TCP connect succeeded; the error lies in a later step or a different connection.

A packet capture on the client only shows what is observed at that capture point. Offloads, virtual interfaces, container network namespaces, and capture placement can make packets appear differently than on the wire.

## 5. Capturing Packets on the Server to Find the Drop Point

If you have access to the server, capture the same tuple on the receiving interface:

~~~bash
sudo tcpdump -ni any -nn -tttt -vv 'tcp and host 198.51.100.10 and port 443'
~~~

In this example, `198.51.100.10` is the client address or the NAT address actually seen by the server. If a proxy/NAT is present, the source address on the server may differ from the address on the client.

Comparing captures at both ends:

| Client capture | Server capture | Investigation direction |
|---|---|---|
| No outgoing SYN seen | No SYN seen | Application, DNS, local route, OUTPUT firewall, or wrong capture |
| Outgoing SYN seen | No incoming SYN seen | Outbound network, ACL/security group, NAT, route, or intermediate device |
| Outgoing SYN seen | Server sees SYN but does not reply | Host firewall, listener, SYN backlog, TCP stack, or server load |
| Outgoing SYN and server-side SYN-ACK seen | Client does not see SYN-ACK | Return route, firewall/NAT state, asymmetric routing |
| Client sees SYN-ACK but no ACK | Server sees SYN-ACK sent | Client stack/policy or packet does not match connection state |
| Client sees full handshake | Server sees full handshake | TCP is established; check TLS, proxy, protocol, or app |

Whenever possible, synchronize clocks across both hosts (NTP/chrony) and record timestamps. If clocks are not synchronized, you can still correlate tuples, sequence/acknowledgment numbers, and packet order, though you should not compare absolute timestamps directly.

## 6. Checking Whether the Server Is Actually Listening on the Port

On Linux, use `ss`:

~~~bash
# List TCP listeners and processes if privileged
sudo ss -lntp

# Check only port 443
sudo ss -lntp 'sport = :443'
~~~

Verify:

- Is there a LISTEN socket on the right port?
- Is the listener bound to `0.0.0.0`, a specific interface address, or only `127.0.0.1`?
- Is the listener bound to IPv6 `::` and how does the system handle dual-stack?
- Is the process running in the right network namespace/container?
- Is the actual port different from the port the client is calling?

A service bound only to `127.0.0.1:443` can accept local connections but will not accept connections from network interfaces. A service bound to an old interface address may not receive packets arriving on a new address after a network configuration change.

If the port has no listener, the host usually returns an RST for a SYN unless a firewall/policy drops it beforehand. If the listener exists but the SYN cannot reach the host, check the network path before changing the service.

## 7. Checking SYN-SENT and SYN-RECV States

On Linux:

~~~bash
# Client sockets waiting for SYN-ACK
ss -tn state syn-sent

# Server sockets waiting for the final ACK
ss -tn state syn-recv

# TCP socket summary
ss -s
~~~

- `SYN-SENT` on the client indicates that connect is waiting for a handshake reply.
- `SYN-RECV` on the server indicates that the server processed the SYN and is waiting for the final ACK.
- Many `SYN-RECV` sockets can appear under high load or high new-connection rates; compare against baseline and backlog.

If the client remains in `SYN-SENT` while the server sees no SYN, the issue is likely before the server. If the server has lingering `SYN-RECV` entries and the final ACK never arrives, investigate the return path or client-side path. If the server has no `SYN-RECV` and the capture also sees no SYN, check the ingress path/firewall.

## 8. Checking Routes and Source Address on the Client

A machine can have multiple interfaces, VPNs, policy routing, or default gateways. The route to the server may go through a different interface than expected.

On Linux:

~~~bash
ip route get 203.0.113.20
ip rule show
ip route show table all
~~~

`ip route get` shows the route the kernel expects to use for a specific destination, including the interface and source address chosen under current conditions. If the application binds a source address or uses a socket mark, the routing outcome may differ; check within the same context.

If the client has multiple outbound paths:

- Identify the interface and source IP actually selected.
- Check whether a VPN or policy routing prefers another route.
- Check whether the source address is still assigned to the interface.
- Check whether the return route is compatible.
- Check the application's network namespace/container rather than only the host namespace.

On Windows:

~~~powershell
route print
Get-NetRoute -AddressFamily IPv4
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` can show the source address, interface, and TCP connect result depending on Windows version capabilities.

## 9. Firewall DROP, REJECT, and Security Groups

A firewall can handle a SYN in several ways:

| Policy | Behavior | Client-side symptom |
|---|---|---|
| ACCEPT/ALLOW | Lets the packet pass | May receive SYN-ACK if the service responds |
| DROP | Silently discards the packet | Usually retransmits and then times out |
| REJECT with TCP reset | Returns RST | Usually fast connection refused |
| REJECT with ICMP | Returns ICMP unreachable/admin prohibited | May receive an immediate unreachable error |

Filtering layers to check:

- Firewall on the client (OUTPUT).
- Firewall on the server (INPUT).
- Firewalls between the two networks.
- Cloud security groups or network ACLs.
- Router ACLs and policy-based routing.
- Firewalls/NAT on VPNs or site-to-site tunnels.
- Kubernetes NetworkPolicy, CNI policies, or host firewalls on nodes.
- Load balancer listeners, target groups, and health checks.

A rule may apply only to a specific subnet, source IP, port, protocol, interface, or security zone. Check the exact tuple shown by the packet capture rather than just looking at service names.

On Linux, depending on whether the system uses nftables, iptables, or firewalld:

~~~bash
sudo nft list ruleset
sudo iptables -nvL
sudo firewall-cmd --list-all
~~~

Not every system uses all three. `iptables` may be a compatibility frontend for `nftables`. Read the tool actually managing the firewall on that machine and inspect rule counters/logs.

Do not disable the entire firewall for a "quick test." If you need to test a rule, scope it by specific source, destination, protocol, and port, with a time limit and a rollback plan.

## 10. Checking the Path with TCP Traceroute

Standard traceroute may use UDP or ICMP. If the application times out when connecting via TCP to a specific port, TCP traceroute can provide clues closer to the actual flow:

~~~bash
traceroute -T -p 443 -n 203.0.113.20
~~~

Depending on available tools, you can also use:

~~~bash
mtr -T -P 443 -r -c 30 203.0.113.20
~~~

On Windows, `tracert` primarily uses ICMP; `Test-NetConnection -TraceRoute` may provide a path depending on OS capabilities.

Traceroute only infers hops from probe replies. A `*` hop means the probe did not receive a reply within its timeout; that router may still forward SYN packets normally. TCP traceroute also does not replace an actual connect to the target service, as load balancers/firewalls may classify probes and application flows differently.

## 11. NAT, Conntrack, and Middlebox State

NAT can rewrite source/destination IPs or ports and store mappings so return packets route back to the right host. Stateful firewalls also store connection tracking state. If state is not created, expires, or the conntrack table is full, packets can be dropped even when basic routing is correct.

Common scenarios:

- SNAT changes the source port; the server sees the NAT address instead of the client.
- DNAT forwards a public IP/port to a different backend.
- A load balancer receives SYN but has no healthy backend.
- Conntrack state expires or is deleted while the connection is still used by the application.
- The conntrack table hits its limit and cannot create new entries.
- Outbound and return traffic traverse different firewalls/NATs, so a stateful device does not see both directions.

Linux has conntrack tools:

~~~bash
sudo conntrack -S
sudo conntrack -L -p tcp
~~~

These commands require appropriate privileges and the `conntrack-tools` package. Check insert-failed/drop counters or related entry states; exact syntax and counter names depend on version.

For load balancers, check the listener, frontend, backend pool, health checks, source preservation/SNAT mode, and timeouts separately. A connection to a VIP does not necessarily go straight to the backend host you are capturing on.

## 12. SYN Backlog, Accept Queue, and Server Load

A server can receive a SYN yet fail to complete or accept the connection in time if overloaded. Distinguish:

- **SYN backlog:** manages connections waiting to complete the handshake.
- **Accept queue:** established connections waiting for the application to call `accept()`.
- **Application worker queue:** requests inside the application waiting for a worker to process them.

If the server receives SYN without replying with SYN-ACK, check the host firewall, TCP stack, resources, and SYN backlog. If the handshake completes but the application cannot accept fast enough, the client may see connect succeed while subsequent requests are slow or time out.

On Linux, some relevant indicators:

~~~bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
ss -lnt
ss -s
nstat -az | grep -E 'Listen|Syncookies|Retrans'
~~~

In `ss -lnt`, for a listener, `Recv-Q` usually reflects the number of connections waiting to be accepted and `Send-Q` shows the current backlog limit. Exact interpretation depends on the kernel and iproute2 version.

SYN cookies can help a server handle certain SYN backlog pressure situations without storing full state for every SYN immediately. They are not a substitute for capacity planning, rate limiting, or DDoS protection.

Do not blindly increase `somaxconn` or `tcp_max_syn_backlog`. First determine whether the backlog is actually full, whether the application calls `accept()` quickly enough, and which limits are currently enforced.

## 13. Testing Ports and Services with the Right Tools

### Linux/macOS: netcat

~~~bash
nc -vz -w 3 203.0.113.20 443
~~~

This command attempts a TCP connect with a 3-second timeout. It tests the TCP handshake, not TLS certificates or HTTP content.

### Checking TLS After TCP Connect

~~~bash
openssl s_client -connect 203.0.113.20:443 -servername api.example.test
~~~

Use `-servername` to send SNI when the server selects a certificate by hostname. A successful TCP connect followed by a TLS failure points to an issue in the TLS stage or endpoint configuration.

### Checking HTTP

~~~bash
curl -v --connect-timeout 3 --max-time 10 https://api.example.test/
~~~

`--connect-timeout` limits connection establishment time; `--max-time` limits total operation time. Read the output to see whether the failure occurred during resolve, connect, TLS, or HTTP.

### Windows PowerShell

~~~powershell
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
~~~

Inspect `TcpTestSucceeded`, `RemoteAddress`, `SourceAddress`, and the selected interface. If the hostname has both A and AAAA records, test IPv4 and IPv6 separately with appropriate tools to detect a broken address family.

## 14. DNS and Multiple Destination Addresses

A hostname can resolve to multiple IPv4 (A) and IPv6 (AAAA) addresses. An application may try one address first, fall back to another, or use Happy Eyeballs. Consequently, a timeout may affect only one address or one IP family.

On Linux:

~~~bash
getent ahosts api.example.test
dig api.example.test A
dig api.example.test AAAA
~~~

On Windows:

~~~powershell
Resolve-DnsName api.example.test
~~~

Then test each specific address while keeping the hostname/SNI when checking TLS. Connecting directly to an IP without sending SNI can hit a different certificate or virtual host and produce a different error from the original issue.

If IPv4 works while IPv6 times out, check IPv6 routes, firewall rules, listeners on IPv6 addresses, the gateway, and the return path. Do not declare the entire service broken based on a single address family.

## 15. Source Port, Ephemeral Ports, and Local Bind Errors

A client usually uses an ephemeral source port chosen by the kernel. If an application binds a fixed source port or binds the wrong source address, it can encounter a local error before any SYN is sent.

Notable local errors:

- `EADDRNOTAVAIL`: source address is no longer valid or not assigned on the host.
- `EADDRINUSE`: local address/port is already in use or has a bind conflict.
- `EMFILE` / `ENFILE`: out of file descriptors for the process or system.
- `ENOBUFS` / `ENOMEM`: insufficient buffers or memory to create the socket/packet.
- `EACCES` / `EPERM`: local policy or permissions prevent the operation.

If there are many short-lived outbound connections, check the ephemeral port range and connections in states holding tuples. On Linux:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan
~~~

Port exhaustion typically triggers local allocation/bind errors or prevents the application from opening new connections; it differs from sending a SYN and receiving no SYN-ACK. Read the error code and packet capture to distinguish them.

## 16. Application Timeout vs. TCP Retransmission Timeout

Multiple deadlines coexist:

1. DNS resolution timeout.
2. Application-configured TCP connect timeout.
3. Kernel SYN retransmission schedule.
4. Proxy/load balancer connect timeout.
5. TLS handshake timeout.
6. HTTP request/response timeout.
7. Overall operation deadline.

An application may cancel `connect()` before the kernel finishes all retransmissions. A proxy may time out upstream faster than the client timeout. A service mesh sidecar may open its own connection with its own deadline.

Logs should separate `dns_duration`, `connect_duration`, `tls_duration`, `time_to_first_byte`, and `total_duration`. A single `request_timeout` field is not enough to tell which stage stalled.

If an application uses non-blocking connect, the initial state is usually `EINPROGRESS`; once the socket becomes writable, it must read `SO_ERROR` to determine whether connect succeeded or failed. A writable event by itself does not mean the connection succeeded.

## 17. When Handshake Succeeds but the Application Still Times Out

If captures show SYN, SYN-ACK, and ACK, TCP is established at the observed endpoints. Shift the investigation to:

- TLS handshake, certificate chain, SNI, ALPN, or mTLS.
- Proxy accepting the connection while its upstream connect times out.
- Server accepting the connection while its worker pool is exhausted.
- Application waiting for complete request framing bytes or a message delimiter.
- Client and server disagreeing on protocol/version.
- MTU/PMTU black hole preventing larger post-handshake data from passing.
- Slow backend processing or an unresponsive downstream dependency.

A connect timeout in application-level logs might actually be the timeout of an upstream connection opened by a proxy rather than the client-facing TCP leg. Use connection IDs and per-leg logs to pinpoint which socket timed out.

## 18. Packet Capture: Patterns to Recognize

### SYN Retransmission, No Reply

~~~text
Client -> Server: SYN
Client -> Server: SYN retransmission
Client -> Server: SYN retransmission
...
Client: connect timeout
~~~

Investigate silent drops, routing, ACLs, server overload, or the return path. A capture on the server shows whether the SYN arrived.

### Fast Server Rejection

~~~text
Client -> Server: SYN
Server -> Client: RST, ACK
Client: connection refused
~~~

Check the listener, port, bind address, and firewall REJECT rules.

### Handshake Completes

~~~text
Client -> Server: SYN
Server -> Client: SYN, ACK
Client -> Server: ACK
Client -> Server: TLS ClientHello or application data
~~~

If the failure occurs afterwards, stop investigating it as a SYN timeout. Move to TLS/protocol/application.

### SYN-ACK Seen Only on the Server

~~~text
Client -> Server: SYN
Server -> Client: SYN, ACK
Client: does not see SYN, ACK
~~~

Check the return route, egress/ingress firewalls, NAT/conntrack, asymmetric paths, and post-NAT source/destination tuples.

## 19. Ordered Investigation Checklist

1. Record hostname, selected destination IP, port, protocol, source address, timestamp, and exact error code.
2. Verify DNS A/AAAA records and test each specific address if multiple results exist.
3. Check the route/source interface on the actual host or network namespace of the application.
4. Test TCP connect to the right port using `nc`, `Test-NetConnection`, or an equivalent tool.
5. Capture packets on the client to determine whether SYN leaves the host, retransmits, and receives any reply.
6. Capture packets on the server to determine whether SYN arrives and whether the server emits SYN-ACK/RST.
7. Check listener, bind address, `SYN-SENT`, `SYN-RECV`, accept queue, and server load.
8. Check firewalls, security groups, ACLs, NAT, conntrack, and load balancers in both directions.
9. Use TCP traceroute/MTR as path clues, without treating `*` hops as proof of application traffic drops.
10. If the TCP handshake completes, check TLS, proxy upstreams, framing, and application logs.
11. Compare timeout settings across client, kernel, proxy, and server; identify which deadline expires first.
12. After any policy change, repeat the exact same test and verify that the packet path changed as expected.

## 20. Quick Inference Matrix

| Evidence | Grounded conclusion | Next step |
|---|---|---|
| No SYN in client capture | Not yet proven that client emitted SYN | Check DNS, code path, route, bind, and capture interface |
| Client sends SYN, server does not see it | Lost/filtered before server capture point or took a different path | Check route, ACL, security group, NAT, and capture at controlled hops |
| Server sees SYN, no SYN-ACK/RST | Server-side path/stack did not respond | Check INPUT firewall, listener, backlog, CPU, and counters |
| Server sends SYN-ACK, client does not receive it | Return path issue or tuple/state mismatch | Check reverse route, NAT/conntrack, firewall, and intermediate capture |
| Client receives RST | Active rejection response occurred | Check listener and REJECT rules |
| Three-way handshake complete | TCP connect has finished | Check TLS, proxy, protocol, and application |
| Only IPv6 times out | Issue may be confined to the IPv6 path/listener | Check AAAA, IPv6 route, firewall, and bind |
| Connect timeout only under high load | Backlog, connection table, ports, or resources may be exhausted | Measure queues, conntrack, ephemeral ports, CPU, and FDs |

## 21. Common Misconceptions

- **Unanswered SYN means the server is off:** false. Packets can be filtered or lost anywhere along the path.
- **A closed port always causes a timeout:** usually a port with no listener returns RST; a firewall DROP is what normally causes a timeout.
- **Successful ping proves the TCP port is open:** false. ICMP and TCP can be governed by different policies.
- **Traceroute showing `*` proves the router drops traffic:** false. The router may simply not respond to probes.
- **Client seeing SYN-ACK means the server application is ready:** false. It only indicates the TCP endpoint responded; the application may not have accepted or processed the request yet.
- **Server capture not seeing SYN means the packet definitely did not reach the server:** only true for that capture point and time; verify the right interface, namespace, VLAN, NAT, and capture placement.
- **Increasing timeout always fixes connect timeout:** false. It may only make the application wait longer while routes or policies still drop packets.
- **Disabling the firewall is the default diagnostic step:** unsafe and can mask the root cause; check specific counters/rules and test narrowly scoped changes.
- **TCP connect succeeding means TLS/HTTP also succeed:** false. TLS and application protocols are stages after the handshake.
- **A working outbound route guarantees a working return route:** false. Routing can be asymmetric and stateful firewalls must see matching traffic.

## 22. Key Takeaways

- The TCP handshake consists of SYN, SYN-ACK, and ACK; connect timeout usually happens when the handshake fails to complete before the deadline.
- Unanswered SYN retransmissions can stem from outbound drops, return drops, firewalls, NAT, routing, or server overload.
- RST usually indicates active rejection; silent DROP usually leads to retransmissions and timeout.
- Simultaneous packet captures at both client and server are the fastest way to find where SYN or SYN-ACK disappears.
- `ss -lntp`, `ss -tn state syn-sent`, and `ss -tn state syn-recv` help inspect listeners and TCP states on Linux.
- `ip route get`, `ip rule`, firewall rules, and source addresses verify the actual path.
- Check host firewalls, network ACLs/security groups, NAT/conntrack, load balancers, and return routes in both directions.
- SYN backlog and accept queue are two distinct queues; a completed handshake does not guarantee the application accepts or processes requests in time.
- DNS can return multiple addresses; test IPv4 and IPv6 separately when results are inconsistent.
- Distinguish connect timeout from TLS, request timeout, and proxy upstream timeout.
- Ping/traceroute only provide clues; verify the exact TCP port and application protocol before concluding.
- Do not disable firewalls or raise timeouts blindly; make scoped changes and verify with packet captures.

When troubleshooting a connect timeout, trace the SYN from client to server and then trace the SYN-ACK on the return path. Identify the last packet observed at each capture point, then inspect routes, firewalls, NAT, listeners, and backlogs in that exact direction. Only shift focus to TLS and the application once the handshake has completed. This layered separation keeps you from mistaking TCP connection failures for upper-layer service errors.
