# Connection Refused, Filtered, and Timeout

When an application opens a TCP connection, calling `connect()` does more than send data to a port. The client must complete a TCP handshake with the exact destination address and port. If the peer refuses, a firewall drops packets, the path loses packets, or the response cannot return, the connection can fail in different ways.

Three common outcomes are **connection refused**, **filtered** (traffic is filtered or lacks a clear enough response to determine port state), and **timeout** (the wait period expired). These are not three equivalent TCP states. Each outcome is a diagnostic clue to isolate the issue; the application error message should be combined with packets observed on the network.

In the `NETWORK_PROTOCOL_TCP_UDP` module, this lesson connects handshake mechanics, sockets, and TCP states to real-world troubleshooting. After this lesson, you will be able to explain at which step a `connect()` call failed, read SYN/SYN-ACK/RST sequences, distinguish server responses from firewall behavior, and select appropriate inspection tools on Linux, Windows, or Wireshark.

## 1. How Does the TCP Handshake Work?

TCP establishes a connection using the three-way handshake. Suppose a client wants to connect to a server at `203.0.113.20` on TCP port `443`:

~~~text
Client                                          Server
  |                                               |
  |  SYN, Seq = x                                 |
  |---------------------------------------------->|
  |                                               |
  |  SYN + ACK, Seq = y, Ack = x + 1              |
  |<----------------------------------------------|
  |                                               |
  |  ACK, Ack = y + 1                             |
  |---------------------------------------------->|
  |                                               |
  |            TCP connection established         |
~~~

1. **SYN:** the client sends a connection-opening request and announces its initial sequence number, denoted `x`.
2. **SYN-ACK:** the server accepts the request at the TCP level, sends the server's initial sequence number `y`, and acknowledges the client's SYN with `Ack = x + 1`.
3. **ACK:** the client acknowledges the server's SYN with `Ack = y + 1`. Both ends can begin exchanging TCP data.

SYN and FIN each consume one position in the sequence number space, so the ACK for SYN is normally the initial sequence number plus one. Actual sequence numbers are typically initialized from unpredictable values; `x` and `y` are symbolic placeholders for explanation.

On the client side, the socket typically transitions to `SYN-SENT` while waiting for a response. On the server side, the listening socket receiving SYN can create `SYN-RECEIVED` state while waiting for the final ACK. After the handshake completes, the connected socket transitions to `ESTABLISHED`.

The server uses a `LISTEN` socket to wait for new connections. When the handshake succeeds, the operating system provides a separate connected socket for that session; the listening socket continues accepting new requests. Thus, multiple clients can connect to the same service port.

## 2. Connection Refused: The Other Side Actively Refuses

When a client sends SYN to a TCP address/port with no matching listening socket, the receiving side's TCP stack typically returns an **RST** (reset) packet, often accompanied by ACK. The client receives this response, and the `connect()` call typically terminates quickly with an error such as `Connection refused` or `ECONNREFUSED`.

~~~text
Client                                          Server
  |                                               |
  |  SYN                                          |
  |---------------------------------------------->|
  |                                               |
  |  RST + ACK                                    |
  |<----------------------------------------------|
  |                                               |
  |  connect() returns error: Connection refused  |
~~~

This is a clear response that the TCP connection was not accepted at the endpoint or by a device replying on behalf of the endpoint. However, RST does not definitively prove the application process is down. Possible causes include:

- No process is bound to the destination TCP port.
- The service is bound only to the loopback address or a different IP address.
- The service listens only on IPv4 while the client connects to an IPv6 address, or vice versa.
- The service is restarting, just stopped, or has not yet opened its listening socket.
- A firewall uses a REJECT policy and actively returns TCP RST.
- NAT or port forwarding routes the connection to the wrong host or internal port, where no matching service exists.

Therefore, check the IP address, protocol, and port the client is actually using, then inspect listening sockets on the server. If RST appears in a packet capture, determine whether the RST originated from the server or an intermediary device by capturing on both sides if possible.

## 3. Filtered: Packets Blocked or No Response Received

Many diagnostic or port-scanning tools use the label **filtered** when they do not receive a clear enough response to determine whether a port is open or closed. A common cause is a firewall using a DROP policy: it silently discards the SYN packet rather than sending RST or an error notice.

~~~text
Client                     Firewall                    Server
  |                           |                        |
  |  SYN                      |                        |
  |-------------------------->|  DROP                  |
  |                           X                        |
  |                                                    |
  |  No response; client may retransmit SYN            |
  |                                                    |
~~~

In this case, the client does not know for sure whether SYN was dropped by a firewall, lost in transit, or reached the server while the response failed to return. The label filtered describes an observed outcome, not an internal TCP state.

A firewall can also use a **REJECT** policy instead of DROP. REJECT typically sends an explicit response, such as TCP RST or an ICMP unreachable/prohibited message. Some tools classify this case differently from filtered depending on the response type and implementation.

Common causes:

- A firewall on the client, server, or network device blocks TCP SYN.
- An access control list (ACL) permits only certain source addresses.
- A NAT device lacks an appropriate port-forwarding rule.
- The return path traverses a different router or policy than the forward path, preventing SYN-ACK from reaching the client.
- An intermediate network drops packets or a security appliance rate-limits connections.

If a client-side capture only shows SYN sent repeatedly with no response, you cannot conclude with certainty which device blocked the packet. Capturing simultaneously on the server interface and checking firewall logs helps determine where the packet stopped.

## 4. Timeout: Connection Does Not Complete Before the Deadline

**Timeout** is the outcome when the application or operating system waits past the allowed time without receiving the condition needed to proceed. For TCP, the common case is the client sending SYN without receiving SYN-ACK or RST before the timeout expires.

TCP typically retransmits SYN when no response arrives. The wait interval between retransmissions usually increases according to the operating system's algorithm. The retry count and total wait duration depend on the operating system, socket configuration, and application; do not rely on a fixed number of seconds across all machines.

~~~text
Client                                          Network / Server
  |                                                  |
  |  SYN                                             |
  |------------------------------------------------->|
  |                                                  |
  |  No response received                            |
  |                                                  |
  |  Retransmitted SYN                               |
  |------------------------------------------------->|
  |                                                  |
  |  Still no response                               |
  |                                                  |
  |  Wait time expired                               |
  |  connect() returns timeout error                 |
~~~

Timeout does not prove the port is closed. It only indicates the connection did not complete within the time limit. SYN may have been DROPPed, packets lost, the server failed to reply in time, or the reply packet was lost on the return path.

Besides timeouts during TCP connect, an application can also time out at later stages:

- **DNS timeout:** failed to resolve the hostname to an IP address.
- **TCP connect timeout:** failed to complete the TCP handshake.
- **TLS handshake timeout:** TCP connected, but TLS negotiation did not finish.
- **Application timeout:** connection established, but the application or server did not answer the request on time.

Reading error messages and logs by stage helps avoid confusing a DNS query or HTTP response timeout with a TCP handshake timeout.

## 5. Reading Packet Traces to Distinguish the Three Cases

The most important difference lies in the response observed after SYN:

| Trace at Client | Initial Interpretation | What to Check |
|---|---|---|
| SYN followed by RST/ACK | Endpoint or intermediary device refused connection | Check listener, bind address, and REJECT policy |
| Repeated SYN, no response | Packet or response may be DROPPed/lost | Check firewall, ACL, routes, and return path |
| SYN, SYN-ACK, then ACK | TCP handshake succeeded | If application still fails, check TLS and application protocol |
| SYN-ACK sent by server but not seen by client | Possible return-path or intermediary device issue | Capture on both sides, check NAT and asymmetric routing |
| Handshake completes before RST appears | Connection was established before being reset | Check process, application, proxy, or intermediary device |

An RST packet does not always originate from the application server. A stateful firewall, load balancer, or proxy can actively reset a connection. The RST packet's source IP address is a useful clue, though intermediary devices can spoof the endpoint's source address; capturing at multiple points and correlating logs is more reliable.

When capturing on the client, pay attention to both outbound and inbound directions. If you only capture outgoing SYNs without seeing a response, that capture alone does not reveal whether SYN reached the server. If the server records SYN and emits SYN-ACK, yet the client never sees SYN-ACK, focus on the return path.

## 6. Causes to Check on the Server

When encountering connection refused or timeout, first verify whether the service is actually listening on the right endpoint.

### Checking Listening Sockets on Linux

~~~bash
# List listening TCP sockets
sudo ss -lntp

# View only listeners with source port 443
sudo ss -lntp 'sport = :443'

# View connections waiting to finish handshake on the server side
sudo ss -nt state syn-recv
~~~

In the output, inspect the Local Address:Port column. Cases like `127.0.0.1:443`, `0.0.0.0:443`, `[::1]:443`, and `[::]:443` have different acceptance scopes. `0.0.0.0` typically denotes all local IPv4 interfaces; `::` is the IPv6 wildcard, and whether it accepts IPv4-mapped traffic depends on operating system and socket configuration.

### Checking Sockets in Windows PowerShell

~~~powershell
# Find TCP listeners on port 443
Get-NetTCPConnection -State Listen -LocalPort 443 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Look up the process owning the socket, replacing 1234 with the PID above
Get-Process -Id 1234

# View connections in SYN-SENT or SYN-RECEIVED state
Get-NetTCPConnection |
  Where-Object { $_.State -in @('SynSent', 'SynReceived') } |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

If there is no listener, check whether the service started successfully and whether logs report errors binding the port or address. If there is a listener, verify it is bound to the right IP address and IP version that the client is using.

## 7. Testing from the Client

Test connecting using a specific IP address and port to separate connection errors from name resolution errors.

### Linux and macOS

~~~bash
# Try opening TCP to an address/port; wait at most 3 seconds per nc settings
nc -vz -w 3 203.0.113.20 443

# View DNS, TCP, TLS, and HTTP details; limit connect timeout
curl -v --connect-timeout 5 https://service.example/

# View the route selected by the kernel on Linux
ip route get 203.0.113.20
~~~

Messages from `nc` vary across versions. A refused result usually indicates an RST or explicit rejection response; timeout indicates no suitable response arrived before the deadline. `curl -v` helps determine whether the process stalls at name resolution, TCP connect, TLS, or the HTTP exchange.

### Windows PowerShell

~~~powershell
# Test TCP connection to a specific IP and port
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed

# Test name resolution separately if using a hostname
Resolve-DnsName service.example
~~~

The `TcpTestSucceeded` field indicates whether the TCP test established a connection. If the result is `False`, check the destination address, wait time, and routing information; this result alone does not reliably distinguish DROP, packet loss, or endpoint refusal unless the tool displays a specific response.

## 8. Capturing Packets with tcpdump and Wireshark

On Linux, you can capture packets between client and server by IP/port:

~~~bash
sudo tcpdump -ni any 'host 203.0.113.20 and tcp port 443'
~~~

In Wireshark, the following display filters help focus on handshakes and errors:

~~~text
# Connection-opening SYN, without ACK
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK from receiving side
tcp.flags.syn == 1 && tcp.flags.ack == 1

# TCP RST
tcp.flags.reset == 1

# TCP retransmission recognized by Wireshark
tcp.analysis.retransmission

# IPv4 ICMP reporting administratively prohibited
icmp.type == 3 && icmp.code == 13
~~~

A capture-reading workflow:

1. Filter by server IP and destination TCP port.
2. Locate the first SYN from the client, noting source IP/port and destination IP/port.
3. Look for returning SYN-ACK or RST on the same stream.
4. If SYN-ACK exists, check the client's final ACK.
5. If SYN is retransmitted, check whether any responses appear between attempts.
6. If capturing on the server, determine whether SYN arrives at the server interface and whether a response is emitted.

For example, if the client sends SYN multiple times and the server sees no SYNs, the issue may lie along the path or at a filter in front of the server. If the server receives SYN without emitting SYN-ACK, check the listener, local firewall, and system state. If the server emits SYN-ACK but the client never receives it, check the return path, NAT, and ACLs in the reverse direction.

## 9. NAT, Firewalls, and Asymmetric Routing

A TCP connection requires both a working forward path and return path. With NAT, a router can create a mapping from a public endpoint to an internal address/port. If the mapping is wrong, expired, or points to a host with no listener, the outcome can be refused or timeout depending on how the device handles it.

A stateful firewall normally permits reply packets belonging to a tracked connection. If the return path passes through a different device lacking matching state, SYN-ACK or ACK can be dropped. This is a form of asymmetric routing that can prevent the handshake from completing.

When checking firewall rules, identify all components completely:

- Protocol is TCP.
- Client source address and source port.
- Destination address and service port.
- Traffic direction and traversed interface.
- Policy is ACCEPT, DROP, or REJECT.
- NAT/port forwarding rules and return path if applicable.

Do not open access to all addresses just to test a connection. Use specific source, destination, and port values in the test; check logs or packet counters to determine which rule is taking effect.

## 10. Symptom-Based Diagnostic Examples

### Case A: Connection Refused Immediately

The client runs `nc -vz 203.0.113.20 443` and receives `Connection refused`. The capture shows SYN going out and RST/ACK returning almost immediately.

Troubleshooting direction:

1. On the server, check `ss -lntp` or `Get-NetTCPConnection -State Listen`.
2. Verify whether the service is bound to the address the client is accessing.
3. Check whether RST originates from the server or a firewall/load balancer.
4. If no listener exists, inspect startup logs and service port configuration.

### Case B: Connection Waits Long and Times Out

The client sends SYN multiple times without seeing SYN-ACK or RST. Some clients in one network can connect, while another network cannot.

Troubleshooting direction:

1. Compare source addresses of working clients and failing clients.
2. Check whether ACLs or firewalls restrict by source IP range.
3. Capture at the server to determine whether SYN arrives.
4. If SYN arrives and SYN-ACK leaves the server, inspect routers/NAT and the return path.

### Case C: TCP Connects, Yet the Web Page Still Hangs

The capture shows SYN, SYN-ACK, and ACK completed. Afterward, the client sends data but receives no application response.

This indicates the TCP handshake succeeded. Check the TLS handshake, proxies, web server logs, authentication, and request processing time. Do not continue treating this as a TCP port error just because the browser eventually reports a timeout.

## 11. Distinguishing Network Errors from Application Errors

Error messages seen by users often bundle multiple stages together. An ordered diagnostic workflow helps narrow the scope:

| Stage | Symptom | Appropriate Tools |
|---|---|---|
| Name resolution | Cannot obtain IP address or gets wrong address | `Resolve-DnsName`, `dig` |
| Routing | No matching route or route uses wrong interface | `ip route get`, `traceroute`, `tracert` |
| TCP handshake | Unanswered SYN, RST, or successful handshake | `nc`, `Test-NetConnection`, `tcpdump`, Wireshark |
| TLS handshake | TCP established but TLS fails or stalls | `curl -v`, TLS logs, Wireshark |
| Application | HTTP or application protocol returns error/slowness | Application, proxy, and server logs |

A successful TCP check only proves a connection can be established to the endpoint at that moment. It does not prove the application service operates properly, the TLS certificate is valid, or the user is authenticated.

## 12. Common Misconceptions

- **Connection refused does not necessarily mean the process is stopped.** The listener may be bound to the wrong address, wrong IP version, or a firewall may be actively sending REJECT.
- **Filtered is not a TCP state.** It is typically how tools describe not receiving a clear enough response.
- **Timeout does not prove the port is closed.** SYN or the response may be lost, DROPPed, or unable to return.
- **RST and timeout are two different traces.** RST is an active response; timeout is an expired wait period without an appropriate response.
- **A completed handshake does not mean the application is ready.** TLS or the application protocol can still fail afterward.
- **Always check the bind address as well.** A listener on loopback does not accept connections from another machine over a LAN IP.
- **Always check both outbound and inbound directions.** A SYN reaching the server without SYN-ACK returning still causes the client to wait and time out.

## Self-Check

1. A client sends SYN to a TCP port with no listener and receives RST/ACK immediately. Which error message does this typically cause in `connect()`?
2. A client sends SYN multiple times without receiving a response. Why can you not yet conclude the port is closed?
3. How do firewall DROP and firewall REJECT differ when observed from the client?
4. The server sent SYN-ACK, but the client did not receive it. Which components should you inspect next?
5. If the TCP handshake completes yet `curl` still waits, which stages after TCP need to be checked?

**Suggested answers:** (1) Typically `Connection refused` or `ECONNREFUSED`. (2) SYN or the reply may have been lost, filtered, or the return path may have an issue; lack of response does not prove the endpoint is closed. (3) DROP silently discards packets so it typically leads to retransmission/timeout; REJECT actively sends RST or an appropriate ICMP notice. (4) Check the return path, NAT, ACLs, intermediate firewalls, and asymmetric routing. (5) Check the TLS handshake, proxies, and application-protocol responses.
