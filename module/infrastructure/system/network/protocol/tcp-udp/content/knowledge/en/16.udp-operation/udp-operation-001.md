# Sending and Receiving Without a Protocol Handshake

UDP (User Datagram Protocol) allows applications to send and receive datagrams without establishing a transport connection beforehand. With TCP, both sides typically perform a handshake to create connection state, after which TCP provides an ordered byte stream and retransmission mechanisms. With UDP, an application can send a datagram to a destination IP address and port as soon as it has the required information.

UDP preserves message boundaries: one datagram send produces one data unit at the UDP layer. However, UDP does not guarantee that a datagram will arrive, arrive in order, arrive only once, or be processed by the destination application. If an application needs those guarantees, it must design them at the application layer or choose a more suitable protocol.

This lesson focuses on the UDP send/receive lifecycle via sockets: creating a socket, binding, sending to a peer, receiving datagrams, handling source addresses, managing buffers, and closing the socket. We will also distinguish the `connect` operation on a UDP socket from a TCP handshake, and learn how to inspect traffic using networking tools.

## 1. Datagrams and UDP Sockets

A **datagram** is an independent unit of data. Each UDP datagram has a short header consisting of:

- Source port: the port of the sending socket, if used.
- Destination port: the port that the sending application wants to reach on the receiving host.
- Length: the length of the UDP header plus payload.
- Checksum: the error-checking field for data transmission; usage and requirements differ between IPv4 and IPv6.

The UDP header is 8 bytes in size. The payload is the application data sent inside the datagram. UDP does not add sequence numbers, ACKs, receive windows, or retransmission mechanisms like TCP.

~~~text
Sending application
    |
    | sendto(payload, destination_address)
    v
UDP socket
    |
    | UDP datagram: source port, destination port, length, checksum, payload
    v
IP network
    |
    v
UDP socket on receiving host
    |
    | recvfrom() -> payload + source_address
    v
Receiving application
~~~

A UDP socket is typically created with an IPv4 or IPv6 address family and the datagram socket type. The application can then:

1. Bind the socket to a local IP address and port if it needs to receive datagrams at a known endpoint.
2. Send datagrams by specifying the destination address and port.
3. Receive datagrams and retrieve the source address information.
4. Close the socket when no longer in use.

Unlike TCP, there is no mandatory connection state that must be established between two applications before sending the first datagram.

## 2. Sending UDP: Specifying the Destination Address

The common API for sending a datagram is `sendto`. The application provides the socket, payload, length, and destination address:

~~~c
sendto(fd,
       payload,
       payload_length,
       0,
       (struct sockaddr *)&destination,
       sizeof(destination));
~~~

This call asks the operating system to send a datagram to the destination address. The application must check the return value to know whether the send operation succeeded locally. A successful send result is not an ACK from the receiving host and does not prove that the destination application read or processed the message.

If the application has not bound the socket, the operating system usually selects an appropriate source address based on routing and assigns an ephemeral port. If the application needs a specific source port, it can bind before sending. Binding a source port is useful when the peer needs to send replies back to the exact same socket or when firewalls and network policies require a deterministic endpoint.

### Python Send Example

~~~python
import socket

destination = ("127.0.0.1", 9000)
payload = b"hello from udp client"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    sent = sock.sendto(payload, destination)
    print("bytes accepted by local socket:", sent)
finally:
    sock.close()
~~~

This example sends to loopback on the same host. The program does not need to call `listen` or `accept`, because UDP has no connection-listening procedure like TCP. Completing `sendto` only indicates that the operating system accepted the data for transmission according to the API; the datagram can still be lost in transit or ignored by the receiving application.

## 3. Receiving UDP: `bind` and `recvfrom`

A UDP server typically binds its socket to a well-known port so the operating system delivers datagrams to the right socket. Then, the server calls `recvfrom` to receive the payload along with the datagram's source address:

~~~c
struct sockaddr_storage peer;
socklen_t peer_length = sizeof(peer);
char buffer[2048];

ssize_t received = recvfrom(fd,
                            buffer,
                            sizeof(buffer),
                            0,
                            (struct sockaddr *)&peer,
                            &peer_length);
~~~

The source address lets the server know which IP and port the datagram came from. If the server wants to reply, it can use `sendto` with the peer address it just received. The server does not need to `accept` a new connection for each client.

### Python Server and Client Example

Server:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

try:
    while True:
        data, peer = sock.recvfrom(2048)
        print("received from", peer, ":", data)
        sock.sendto(b"ack from application", peer)
finally:
    sock.close()
~~~

Client:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)

try:
    sock.sendto(b"ping", ("127.0.0.1", 9000))
    response, server = sock.recvfrom(2048)
    print("response from", server, ":", response)
finally:
    sock.close()
~~~

The `ack` string in the example is an application-defined response payload. UDP does not generate ACKs automatically. If the server is not running, the port is blocked, or the reply is lost, the client may hit its timeout without receiving any datagram.

In production environments, a server typically binds to the address of the interface it needs to serve or to a wildcard address. `0.0.0.0` is the IPv4 wildcard, meaning it receives on matching local IPv4 interfaces. It is not an address that clients on other hosts should use as a destination address. For IPv6, the wildcard is typically represented as `::`; whether an IPv6 socket also receives IPv4 traffic depends on operating system configuration.

## 4. UDP Exchange Lifecycle Without a Handshake

A simple UDP exchange can begin with the very first datagram:

~~~text
Client                                      Server
  |                                           |
  |--- UDP datagram: "query" ---------------->|
  |                                           |
  |<-- UDP datagram: "response" --------------|
  |                                           |
~~~

There is no prior `SYN`, `SYN-ACK`, `ACK` to establish a TCP connection. Each datagram is processed independently at the UDP layer. If the server needs to track session state, client identity, or multi-step workflows, the application must create and manage that state itself.

### Comparing Basic TCP and UDP Operations

| Operation | TCP | UDP |
|---|---|---|
| Socket creation | `SOCK_STREAM` | `SOCK_DGRAM` |
| Server side | `bind`, `listen`, `accept` | `bind` and `recvfrom`/`recv` |
| Client side | `connect` to establish TCP connection | Can `sendto` directly or `connect` the UDP socket to set a default peer |
| Data unit | Byte stream; does not preserve write boundaries | Datagram; preserves each send's boundary |
| Delivery acknowledgment | TCP ACK at the transport layer | No ACK at the UDP layer |
| Retransmission | TCP retransmits automatically per its mechanism | Application decides if needed |
| Closing communication | Closes socket and terminates connection state | Closes local socket; no UDP close handshake |

## 5. UDP `connect` Is Not a TCP Handshake

A UDP socket can call the `connect` API. This is a common point of confusion: calling `connect` on UDP does not send a `SYN`, does not wait for a `SYN-ACK`, and does not establish a reliable connection.

Typically, `connect` on a UDP socket has the following local effects:

- Sets a default peer consisting of a destination IP address and port.
- Allows the application to use `send` or `write` without passing the destination address on every send call.
- Restricts datagrams received on the socket to the chosen peer according to operating system behavior.
- May allow the OS to associate the socket with a route and error state related to that peer.

Example:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.connect(("127.0.0.1", 9000))

try:
    sock.send(b"message to the configured peer")
    response = sock.recv(2048)
finally:
    sock.close()
~~~

Here, `connect` only configures the peer for the UDP socket. If no server is listening, `connect` can still succeed because there is no remote handshake. Errors such as ICMP Port Unreachable may be reported back to the socket later, depending on the operating system, timing, and API.

UDP `connect` does not add ACKs, retransmission, ordering, flow control, or congestion control. If the application needs those properties, it must implement an application protocol or use a transport protocol that provides them.

## 6. Datagram Boundaries and Data Size

UDP preserves datagram boundaries. If a sender sends two datagrams:

~~~text
sendto("ABC")
sendto("DEFG")
~~~

The receiver typically gets two reads corresponding to the two datagrams, rather than a single byte stream `"ABCDEFG"`. This differs from TCP, where one `send` does not correspond to one `recv`; TCP applications must define framing themselves if they need to distinguish messages.

### Receive Buffer Too Small

If a datagram is larger than the buffer the application provides to `recvfrom`, the data exceeding the capacity may be truncated or discarded depending on API/OS behavior. The application must know the protocol's datagram size limits and check for truncation indicators if the API supports them.

You should not treat `recvfrom` returning a byte count equal to the buffer size as proof that the original payload had that exact length. The datagram may have been larger than the buffer. With APIs supporting `recvmsg`, the `MSG_TRUNC` flag or control message information can help detect this case; exact details depend on the platform.

A UDP datagram with an empty payload is still a valid datagram. A receive call returning length `0` can indicate an empty datagram, unlike EOF on TCP. Applications must not interpret every 0-byte read from UDP as the peer closing the connection.

### MTU, Fragmentation, and Practical Limits

UDP syntactically allows payloads larger than what a link can carry in a single IP packet. When a datagram is too large for the MTU:

- IPv4 can fragment the IP packet if policy and flags allow.
- IPv6 routers do not fragment on behalf of the source host; the source can use Path MTU Discovery and fragment at the host when appropriate.
- Losing one IP fragment prevents the entire datagram from being reassembled.
- Firewalls or intermediate networks may block fragments, causing large datagrams to fail even when small datagrams succeed.

Therefore, applications should generally avoid oversized datagrams. The appropriate size depends on path MTU, IP headers, UDP header, encapsulation/VPN overhead, and the protocol. You can use Path MTU Discovery or a conservative payload limit tailored to the deployment environment; there is no single optimal payload number that fits every network path.

## 7. Packet Loss, Duplication, and Reordering

UDP provides no delivery guarantees. Datagrams can:

- Fail to arrive due to packet loss, link errors, queue overflow, or network policy.
- Arrive multiple times if the application or a higher layer retransmits.
- Arrive out of send order due to different paths, routing, or processing.
- Arrive after the application has timed out and discarded the associated session.

If ordering or loss detection is important, the application can add a sequence number to its own header. The receiver uses the sequence number to detect gaps, duplicate datagrams, or late datagrams. If retransmission is needed, the sender needs a request ID, timeout, and retry limit.

Example application header:

~~~text
+----------------+----------------+------------------+
| Message ID      | Sequence       | Payload length   |
+----------------+----------------+------------------+
| Payload bytes                                      |
+----------------------------------------------------+
~~~

This is an illustrative format only. A real protocol must define byte order, version, authentication, size limits, sequence wrap-around handling, and spoofing protection.

### Do Not Turn UDP Retries Into a Traffic Storm

If many clients fail to receive a reply at the same time and retry immediately, the server can be hit by a burst of datagrams. Applications should use jittered backoff, retry limits, total time limits, and send rate controls. For public-facing protocols, consider source address spoofing prevention and response amplification protection.

UDP does not provide congestion control on its own. A high-rate UDP sending application must pace itself or use an application protocol with an appropriate congestion control mechanism. Simply increasing buffers or retrying more aggressively can worsen congestion.

## 8. Unicast, Broadcast, and Multicast

UDP is commonly used for multiple delivery models:

- **Unicast:** a datagram sent from one sender to one destination address.
- **IPv4 Broadcast:** a datagram sent to a subnet's broadcast address; switches/routers and system configuration determine forwarding scope.
- **Multicast:** a datagram sent to a multicast group; receivers join the group to receive traffic via IP multicast mechanisms.

Broadcast is not a feature of the UDP header; it relies on the IP destination address and network support. IPv4 broadcast usually requires enabling the appropriate socket option, such as `SO_BROADCAST` on BSD-style systems. IPv6 does not use broadcast; multicast handles group delivery use cases.

Multicast is useful when one source needs to send the same content to many receivers without sending separate application-layer copies to each recipient. However, receiving traffic depends on group membership, network configuration, IGMP/MLD, and multicast policies. UDP multicast also does not automatically confirm that all group members received the data.

## 9. Blocking, Nonblocking Sockets, and Handling Multiple Datagrams

A `recvfrom` call on a blocking socket can wait until a datagram arrives, the socket encounters an error, or the operation is interrupted. With a nonblocking socket, if no datagram is available yet, the call typically returns an error equivalent to `EAGAIN`/`EWOULDBLOCK` so the application can continue other work.

Servers handling many clients or multiple sockets can use `select`, `poll`, `epoll`, `kqueue`, or I/O completion APIs depending on the operating system. When a socket signals readiness for reading, the application typically reads multiple datagrams until no more data is available or a processing budget is reached to prevent one socket from starving CPU time.

~~~text
event loop:
    wait for readable sockets
    for each ready socket:
        loop:
            try receiving one datagram
            if no more data available:
                break this socket's loop
            authenticate and validate datagram
            process or enqueue to application queue
~~~

When processing datagrams, prevent a single sender from continuously sending and exhausting resources. You can limit size, datagrams per tick, session count, rate per IP/peer, and queue size. These limits should be paired with appropriate authentication policies; UDP source IP addresses can be spoofed in certain scenarios.

## 10. Errors and Network Feedback

UDP has no handshake to check whether the destination port is open before sending. If a datagram reaches a port with no listening application, the receiving host may send an ICMP Destination Unreachable message with code Port Unreachable back to the sender. However, the sender does not always receive this notification:

- ICMP may be filtered by a firewall.
- The notification may be lost or rate-limited.
- The error may be reported asynchronously to the socket on a subsequent send/receive call.
- Error-reporting behavior varies across operating systems and whether the socket is connected.

Therefore, receiving no error does not prove the port is open. Likewise, a successful send call does not prove the server received the datagram.

Common local errors:

| Scenario | What to Check |
|---|---|
| Address family mismatch | Does the IPv4 or IPv6 socket match the destination address? |
| Bind port already in use | Is another process already holding the endpoint? |
| Message too large | Does the payload exceed socket limits, MTU, or protocol limits? |
| Network unreachable | Are routes and network interfaces appropriate? |
| Connection refused / Port unreachable | Was an ICMP error received indicating no listener at the destination port, or is a policy rejecting it? |
| Receive timeout | Did the server receive the datagram and send a reply? Is the return path blocked? |

Specific error names and delivery timing depend on the operating system. When debugging, log the raw error code, peer address, timestamp, message ID, and socket state.

## 11. Inspecting UDP with Networking Tools

### Viewing Bound UDP Sockets

On Linux:

~~~bash
ss -lunp
~~~

On Windows PowerShell:

~~~powershell
Get-NetUDPEndpoint
netstat -ano -p udp
~~~

These commands help identify the local address and port a UDP socket is using. A socket bound to `127.0.0.1` serves IPv4 loopback only; a socket bound to `0.0.0.0` can receive on matching local IPv4 interfaces.

### Test Sending and Receiving

If `netcat` is installed, you can use a version that supports UDP:

~~~bash
nc -u -l 9000
~~~

In another terminal:

~~~bash
printf 'hello\n' | nc -u 127.0.0.1 9000
~~~

Depending on the `netcat` variant, listening syntax may differ. This tool is useful for testing simple payload delivery, but it does not thoroughly test application timeout logic, sequence numbers, retries, or duplicate handling.

### Packet Capture with `tcpdump` and Wireshark

On Linux:

~~~bash
sudo tcpdump -nn -i any 'udp port 9000'
~~~

In Wireshark, you can use display filters:

~~~text
udp.port == 9000
udp.srcport == 9000
udp.dstport == 9000
ip.addr == 192.0.2.10 && udp
~~~

When reading captures, inspect source/destination IP, source/destination port, UDP length, checksum, timing, and payload. Compare captures on both sender and receiver:

- Datagram seen at sender but not at receiver: check routes, firewalls, NAT, packet loss, and capture point.
- Datagram seen at receiver but application has no logs: check bind address, port, socket buffer, receive buffer, and filtering logic.
- Reply leaves server but does not return to client: check return route, firewall, and source address/port after NAT.
- Duplicate or out-of-order datagrams seen: compare application-layer message ID/sequence numbers.

A packet capture at one point only shows that the packet appeared at that point. It does not prove the application read or processed the payload.

## 12. Workflow for Designing and Diagnosing a UDP Exchange

When building or debugging a UDP protocol, follow these steps:

1. **Define endpoints:** choose IPv4 or IPv6, bind address, local port, and peer IP/port.
2. **Define message sizes:** choose a practical payload limit based on MTU and path overhead; handle truncated or oversized datagrams.
3. **Define application framing:** if multiple message types are needed, add explicit message type, version, ID, and length.
4. **Define loss behavior:** decide which messages can be skipped, which require application-layer ACKs, and how retries work.
5. **Prevent duplicates and late data:** use message IDs or sequence numbers, session lifetimes, and stale-data discard policies.
6. **Control rate:** limit datagrams, queue sizes, and send rate; use jittered backoff on retries.
7. **Observe both ends:** log socket endpoints, message IDs, send/receive timestamps, and processing outcomes; capture on sender and receiver when needed.

For example, a telemetry application sending periodic measurements may tolerate losing a sample and need no retries. A device-control application may need message IDs, acknowledgment responses, timeouts, bounded retries, and duplicate-command protection. Both use UDP, yet their application policies differ because their business requirements differ.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| UDP must handshake before sending. | UDP can send the first datagram immediately once the destination address is known. |
| UDP `connect` creates a reliable connection. | UDP `connect` only configures a default peer and datagram filtering on the local socket; there is no handshake. |
| Successful `sendto` means the server received it. | It only indicates the send operation was accepted locally by the operating system. |
| One `recv` can coalesce multiple UDP datagrams like a TCP stream. | Each datagram is a distinct unit; message boundaries are preserved. |
| `recvfrom` returning 0 means the peer closed the socket. | UDP can carry empty-payload datagrams; UDP has no TCP-style stream-close EOF. |
| UDP is always faster than TCP in every application. | UDP reduces built-in mechanisms, but performance depends on size, load, network, and application work. |
| UDP does not need congestion control. | UDP applications must still avoid generating excessive load and need an appropriate congestion control policy. |

## 14. Key Takeaways

- UDP sends and receives datagrams without a transport handshake.
- Applications send with `sendto` or use a default peer after calling `connect` on a UDP socket; servers typically bind and receive with `recvfrom`.
- UDP `connect` does not create a TCP-like connection and provides no ACK, retransmission, flow control, or congestion control at the UDP layer.
- Each datagram preserves its own boundary; an undersized receive buffer can truncate or discard data depending on the API.
- Oversized datagrams risk IP fragmentation and total loss if one fragment is lost; choose payloads suited to path MTU.
- If ordering, deduplication, ACKs, or retries are required, the application must define message IDs, sequence numbers, timeouts, and retransmission policies.
- Check both bound sockets and packet captures at both ends; a successful send or seeing a packet at one point does not prove the destination application processed it.

### Self-Check

1. Why can a UDP client send a datagram to a server immediately without calling `connect`?
2. When a server calls `recvfrom`, what information does it receive besides the payload, and how does it use that information to reply?
3. A UDP socket calls `connect`, but the server is not running. Why can `connect` still succeed, and when might an error appear?
4. If a sender sends two separate datagrams, how can the receiver distinguish them? What happens if the receive buffer is smaller than the datagram?
5. Why can a large UDP datagram fail in transit even though `sendto` on the sender reports no error?
6. A UDP application needs to ensure a command is never executed twice. Propose how to use message IDs, application-layer ACKs, and bounded retries.
