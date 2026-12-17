# ICMP Error Reporting and How Errors Are Delivered to Applications

UDP does not establish connections and does not automatically retransmit lost datagrams. Even so, in certain situations, a UDP sending application can still receive notification that a packet failed to reach its destination. That notification typically comes from **ICMP (Internet Control Message Protocol)** or ICMPv6. A router, destination host, or network device can send an error message back to the source address of the original packet.

For example, an application sends UDP to a port with no listening process. The destination host may return ICMP Destination Unreachable with code Port Unreachable. The operating system on the sending host can map this message into a socket error such as `ECONNREFUSED`. The application receives the error via socket calls or via the operating system's error queue mechanism.

ICMP does not turn UDP into a reliable protocol. Error messages can be filtered, rate-limited, or never reach the application. The application must understand the error type, identify the associated socket and datagram, and decide whether to retry, switch destinations, reduce packet size, or report the error to the user.

## 1. Where Does ICMP Fit in the UDP Sending Process?

UDP operates at the transport layer, whereas ICMP is a control protocol at the Internet layer. When a router or destination host cannot forward or process an IP packet, it can generate an ICMP error message to inform the sender.

A simplified flow:

1. The application calls `sendto()` or `send()` to send a UDP datagram.
2. The kernel encapsulates the UDP data in an IP packet and transmits it onto the network.
3. A router or destination host encounters an error condition, such as no route or no receiving socket at the destination port.
4. The device generates an ICMP error message, usually quoting part of the original packet so the sender can identify which packet caused the error.
5. The ICMP error returns to the sending host.
6. The kernel matches the quoted packet information against the appropriate UDP socket and can record a pending error for that socket.
7. The application observes the error via `recv()`, `recvfrom()`, `getsockopt(SO_ERROR)`, `poll`/`epoll`, or the error queue depending on OS and configuration.

~~~mermaid
sequenceDiagram
    participant A as UDP application
    participant K as Sender kernel
    participant N as Router / destination
    A->>K: sendto(UDP datagram)
    K->>N: IP packet carrying UDP
    N-->>K: ICMP error quoting original packet
    Note over K: Match quoted IP/UDP tuple to socket
    K-->>A: Socket error / error queue event
~~~

An ICMP error is network-layer feedback. It is not a UDP ACK and does not confirm that the destination application read or processed the data.

## 2. What Does an ICMP Error Message Contain?

An ICMP error message has its own header and typically includes part of the packet that triggered the error. The quoted packet portion helps the sending machine determine which datagram the error refers to.

For ICMPv4, traditional error messages include the original IP header and at least the first 8 bytes of the original payload per protocol definition. For UDP, the quoted portion is usually enough to see the UDP source port and destination port. Specific implementations and ICMP types may carry additional data.

For ICMPv6, error messages also embed the offending packet per ICMPv6 rules, subject to size limits and path MTU constraints.

Details commonly needed during analysis:

- Source and destination IP addresses of the original packet.
- Transport protocol of the original packet, e.g., UDP.
- UDP source port and destination port if the quoted section contains the UDP header.
- ICMP Type and Code to identify the error category.
- Address of the device that generated the error, if provided by the notification and retained by the OS.

Ordinary applications do not need to decode raw ICMP packets themselves. The kernel can map errors to `errno` or provide extended metadata via the socket API. Raw sockets and packet captures are useful when you need to inspect the original ICMP message on the wire.

## 3. Common ICMP Errors with UDP

ICMPv4 and ICMPv6 use different type/code numbers. Never use IPv4 type/code tables to interpret an ICMPv6 packet.

### ICMPv4

| ICMP Type | Code | Common Name | General Meaning |
|---:|---:|---|---|
| 3 | 0 | Network Unreachable | Cannot deliver packet to destination network |
| 3 | 1 | Host Unreachable | Cannot reach destination host |
| 3 | 3 | Port Unreachable | Destination host is reachable, but no application is receiving on that UDP port |
| 3 | 4 | Fragmentation Needed | Packet requires fragmentation, yet cannot be fragmented under path conditions |
| 3 | 9, 10, 13 | Administratively Prohibited | Blocked by administrative policy or filtering |
| 11 | 0 | Time Exceeded in Transit | TTL expired while packet was being forwarded |
| 12 | 0 | Parameter Problem | Issue in the IP header |

### ICMPv6

| ICMPv6 Type | Code | Common Name | General Meaning |
|---:|---:|---|---|
| 1 | 0 | No Route to Destination | No route to destination |
| 1 | 1 | Communication with Destination Administratively Prohibited | Blocked by administrative policy |
| 1 | 3 | Address Unreachable | Cannot reach destination address |
| 1 | 4 | Port Unreachable | No application receiving at the destination UDP port |
| 2 | 0 | Packet Too Big | Packet exceeds path MTU |
| 3 | 0 | Hop Limit Exceeded in Transit | Hop Limit expired |
| 4 | 0 | Erroneous Header Field | Invalid header field value |

The lists above cover typical codes, not all ICMP types/codes. Some codes have finer semantics depending on RFCs and platforms. When diagnosing, inspect the IP version, type, code, and quoted original packet.

## 4. What Does Port Unreachable Mean?

A UDP socket does not need a handshake before sending. Thus, a sender can transmit a datagram to a host even when no application is bound to the destination port.

If the destination host receives the packet and has no matching UDP socket, its operating system may send ICMP Port Unreachable back to the sender:

~~~text
Client                                  Server
  |                                       |
  |--- UDP to server:9000 --------------->|
  |                                       | No UDP listener on port 9000
  |<-- ICMP Destination Unreachable ------|
       (Port Unreachable)
~~~

On IPv4, this is typically ICMP Type 3, Code 3. On IPv6, it is ICMPv6 Type 1, Code 4.

This differs from TCP: TCP typically replies to a `SYN` arriving at a port with no listener using an `RST`. UDP has no `SYN`, no handshake connection state, and no default ACK. ICMP Port Unreachable is an error message from the IP stack, not a UDP application reply.

Not every operating system or firewall sends Port Unreachable. Firewalls may drop packets silently, hosts may not respond, or ICMP may be blocked on the return path. Therefore, not receiving ICMP does not prove the destination UDP port is open.

## 5. How the Kernel Maps ICMP Errors Back to a UDP Socket

When an ICMP error returns, the kernel reads the quoted original packet. If there is enough information to identify the UDP flow, the kernel can locate the corresponding socket using addresses and ports, along with socket state and routing rules.

For a UDP socket that has called `connect()` to a peer, mapping is usually clearer because the socket is tied to a specific destination address and port. On some operating systems, an asynchronous error from ICMP may be returned on the next socket call, even though the error originated from a previously sent datagram.

For an unconnected UDP socket, a single socket can send to multiple destinations via `sendto()`. Mapping and error delivery depend on the OS. On Linux, an application can enable `IP_RECVERR` or `IPV6_RECVERR` to receive detailed error metadata in the error queue, including the original destination address and the reporting device's address.

Key points:

- An ICMP error can arrive later than the `sendto()` call that produced the datagram.
- A subsequent syscall can receive an error triggered by an earlier send.
- An error on a UDP socket does not necessarily relate to the payload of the next `recv()`.
- Applications should store send timestamps, destination, port, and request IDs to correlate errors.
- How one operating system binds errors to a socket may differ from another OS.

## 6. Connected UDP vs. Unconnected UDP

UDP has no handshake, yet the socket API allows applications to call `connect()` on a UDP socket. This does not create a network handshake like TCP; it merely binds the local socket to a default peer.

| Characteristic | Connected UDP Socket | Unconnected UDP Socket |
|---|---|---|
| Send destination | One default peer | Can send to multiple destinations via `sendto()` |
| Receiving data | Usually filtered to the associated peer | Can receive from multiple sources, depending on bind and API |
| Sending | Can use `send()` | Typically uses `sendto()` |
| ICMP error mapping | Usually identifies the peer tied to the socket | May need error queue metadata to distinguish destinations |
| Network handshake | None | None |

A connected UDP socket still does not know for certain whether the peer is alive. Calling `connect()` on UDP primarily sets a default peer and lets the kernel apply socket filtering/routing. There is no `SYN`, `SYN-ACK`, or confirmation from the remote host.

On Linux, asynchronous ICMP errors can be delivered to a UDP socket even when the socket is not connected. Portable applications should not assume identical behavior across all operating systems; check platform documentation and use the error queue when distinguishing errors by destination.

## 7. How Applications Observe Errors via the Socket API

There are several ways an application observes errors:

### Errors Returned from `send()` or `sendto()`

Some errors are detected immediately at send time, such as an invalid address or local error. However, ICMP errors are typically asynchronous, so the initial `sendto()` may return the number of bytes successfully handed to the network or accepted by the kernel.

An ICMP error arriving later may be reported on a subsequent socket syscall. Therefore, never treat a successful `sendto()` return as proof the packet reached the destination application.

### Errors Returned from `recv()` or `recvfrom()`

On some platforms, an ICMP error associated with a UDP socket can cause `recv()` or `recvfrom()` to return `-1` and set `errno`. For example, ICMP Port Unreachable can map to `ECONNREFUSED` on Linux for a connected UDP socket.

The error may belong to an earlier datagram. If an application sends multiple datagrams to multiple destinations, be careful when attributing a returned error to the current request.

### `SO_ERROR`

An application can call `getsockopt()` with `SO_ERROR` to read the pending error on a socket:

~~~c
int error_code = 0;
socklen_t error_length = sizeof(error_code);

if (getsockopt(fd, SOL_SOCKET, SO_ERROR,
               &error_code, &error_length) == 0) {
    if (error_code != 0) {
        /* Handle pending socket error */
    }
}
~~~

On many operating systems, reading `SO_ERROR` retrieves and clears the pending error. The application should read the value right away when `poll`/`epoll` signals an error or when a socket operation fails, rather than assuming the error remains available to read later.

### `poll()`, `select()`, and `epoll()`

A socket with an asynchronous error can cause `poll`/`epoll` to signal an error condition, such as `POLLERR` or `EPOLLERR`. The application must call `getsockopt(SO_ERROR)` or read the error queue to obtain details. An error event does not necessarily mean the socket is closed; the application must decide whether to keep using it, reset state, or close the socket.

## 8. Linux Error Queue with `IP_RECVERR`

Linux provides an error queue so applications can retrieve metadata for asynchronous network errors. For IPv4, enable `IP_RECVERR` at level `SOL_IP`. For IPv6, use `IPV6_RECVERR` at level `IPPROTO_IPV6`.

Example enabling extended errors on an IPv4 UDP socket:

~~~c
int enabled = 1;

if (setsockopt(fd, SOL_IP, IP_RECVERR,
               &enabled, sizeof(enabled)) == -1) {
    perror("setsockopt IP_RECVERR");
}
~~~

Then, the application can call `recvmsg()` with the `MSG_ERRQUEUE` flag to read asynchronous errors:

~~~c
char payload[256];
char control[512];
struct sockaddr_storage original_destination;
struct iovec iov = {
    .iov_base = payload,
    .iov_len = sizeof(payload)
};
struct msghdr msg = {0};

msg.msg_name = &original_destination;
msg.msg_namelen = sizeof(original_destination);
msg.msg_iov = &iov;
msg.msg_iovlen = 1;
msg.msg_control = control;
msg.msg_controllen = sizeof(control);

ssize_t n = recvmsg(fd, &msg, MSG_ERRQUEUE | MSG_DONTWAIT);
if (n >= 0) {
    for (struct cmsghdr *cmsg = CMSG_FIRSTHDR(&msg);
         cmsg != NULL;
         cmsg = CMSG_NXTHDR(&msg, cmsg)) {
        if (cmsg->cmsg_level == SOL_IP &&
            cmsg->cmsg_type == IP_RECVERR) {
            struct sock_extended_err *err =
                (struct sock_extended_err *)CMSG_DATA(cmsg);
            /* Read err->ee_errno, ee_origin, ee_type, ee_code */
        }
    }
}
~~~

This example is an illustrative Linux skeleton; a complete program must include the proper headers, check `MSG_CTRUNC`, handle `EAGAIN`/`EWOULDBLOCK`, and validate control message lengths before reading. When the address of the reporting device is needed, Linux provides the `SO_EE_OFFENDER(err)` macro to access the offender address per the extended error structure.

Commonly inspected fields in `struct sock_extended_err`:

| Field | Meaning |
|---|---|
| `ee_errno` | Error mapped to `errno` |
| `ee_origin` | Origin of error, e.g., ICMP or ICMPv6 |
| `ee_type` | ICMP Type or ICMPv6 Type |
| `ee_code` | ICMP Code or ICMPv6 Code |
| `ee_info` | Additional information depending on error type; may contain MTU in certain PMTU errors |
| `ee_data` | Additional data depending on error type |

Original destination information can be returned via `msg_name`; the reporting device's address can be retrieved via `SO_EE_OFFENDER`. Distinguish these two addresses: one is the original datagram's destination, and the other is the origin of the ICMP message.

## 9. IPv6 Uses `IPV6_RECVERR`

For UDP over IPv6, an application can enable `IPV6_RECVERR`:

~~~c
int enabled = 1;

if (setsockopt(fd, IPPROTO_IPV6, IPV6_RECVERR,
               &enabled, sizeof(enabled)) == -1) {
    perror("setsockopt IPV6_RECVERR");
}
~~~

Afterward, `recvmsg(MSG_ERRQUEUE)` can return ancillary data at level `IPPROTO_IPV6` with type `IPV6_RECVERR`. The extended error contains ICMPv6 details such as origin, type, and code.

Never interpret ICMPv6 Type/Code using the ICMPv4 table. For example, ICMPv6 Packet Too Big is Type 2; ICMPv4 Fragmentation Needed is Type 3, Code 4. Both relate to forwarding packets within path MTU, yet their formats and protocol rules differ.

If an application supports both IPv4 and IPv6, handle the two `cmsg` levels and two error-code sets separately. Check the socket's address family and returned metadata before casting `sockaddr`.

## 10. Path MTU Discovery and ICMP Too-Big Notifications

A UDP datagram may be too large for the MTU of a link along the path. With IPv4, a router may need to fragment the packet if DF is not set. If the packet cannot be fragmented, the router can send ICMP Destination Unreachable, Code Fragmentation Needed. With IPv6, routers do not fragment packets on behalf of the source; if a packet is too large, they send ICMPv6 Packet Too Big.

These messages form the basis for **Path MTU Discovery (PMTUD)**. The sender uses the MTU information to reduce outgoing IP packet sizes to fit the path.

For UDP, the application typically must choose an appropriate datagram size itself. If a datagram is large and requires IP fragmentation, losing one fragment prevents the entire datagram from being reassembled. That reduces efficiency and increases the probability of losing the entire message.

Practical recommendations:

- Avoid sending UDP datagrams larger than necessary.
- Prefer small, well-bounded messages sized for path MTU.
- When receiving ICMP Packet Too Big or Fragmentation Needed, update the send size if the application can adapt.
- If using a protocol with PMTU discovery, handle MTU information according to the proper API and IP version.
- Do not assume every MTU-reporting ICMP message will reach the application; firewalls may filter it or the return path may lose it.

## 11. ICMP Time Exceeded and `traceroute`

`traceroute` typically sends probes with incrementing TTL (IPv4) or Hop Limit (IPv6). When TTL/Hop Limit reaches 0 at a router, the router can send ICMP Time Exceeded back to the source. By measuring replies from hops, the tool estimates the path and round-trip times to each router.

Some `traceroute` modes send UDP probes to high destination ports; when a probe reaches the destination host with no service on that port, the host may reply with Port Unreachable to signal arrival. Other modes use ICMP Echo or TCP SYN probes.

`traceroute` does not prove that every hop along the path forwards application traffic identically. Routers may rate-limit or omit ICMP replies, and the return path may differ from the forward path. A hop that does not reply does not necessarily mean data packets are being dropped at that hop.

~~~text
Source ---- UDP probe TTL=1 ----> Router 1
Source <--- ICMP Time Exceeded --

Source ---- UDP probe TTL=2 --------> Router 1 ----> Router 2
Source <--- ICMP Time Exceeded ---------------------

Source ---- UDP probe TTL=3 -----------------------> Destination
Source <--- ICMP Port Unreachable ------------------
~~~

ICMP Time Exceeded is a control message, not an ACK for a UDP datagram, and it does not prove the destination application processed any data.

## 12. ICMP Can Be Filtered or Rate-Limited

ICMP errors are vital diagnostic and control signals, yet some firewalls block ICMP overly broadly or routers rate-limit ICMP generation. When that happens, an application may only observe timeouts even when the original packet encountered a reportable error.

Common scenarios:

- ICMP Port Unreachable is blocked, so the application never learns the destination UDP port has no listener.
- ICMP Packet Too Big is blocked, breaking PMTUD and creating a PMTU black hole.
- ICMP Time Exceeded is rate-limited, causing `traceroute` to display unresponsive hops.
- An ICMP error arrives after the application already timed out or closed the socket, so it is no longer handled as intended.

Never block all ICMP/ICMPv6 by default. Build selective filtering policies that permit essential ICMP types per network architecture and security requirements. ICMPv6 is especially critical for Neighbor Discovery and Path MTU Discovery; overly broad filtering can break IPv6 operation.

ICMP can also be spoofed. Applications should not treat an ICMP error as authenticated proof that the destination server sent the message. Kernels generally verify the quoted packet details before mapping the error, yet applications must still treat errors as potentially imperfect network signals.

## 13. UDP Does Not Automatically Retransmit on ICMP Errors

An ICMP error does not trigger a built-in retransmission mechanism in UDP. UDP keeps no send state, has no UDP-layer sequence numbers, and maintains no retransmission buffer like TCP.

If an application needs to retry after an error, it must decide for itself:

- Whether to retry the same destination.
- Whether the error is transient or permanent.
- Whether to wait with backoff before resending.
- Whether to switch servers or IP addresses.
- Whether payload size can be reduced or datagram size adjusted.
- Whether the request is idempotent or risks duplicate execution.

For example, Port Unreachable usually indicates no listener existed on that port when the packet arrived. Tightly retrying the exact same IP/port rarely helps if service configuration has not changed. Conversely, an error due to a transient routing issue may be retried after a delay, depending on the application.

Do not retry all ICMP errors identically. Classify by `errno`, ICMP type/code, original destination, and request context.

## 14. Example Error Handling by Category

| Observed Error | Possible Interpretation | Typical Application Action to Consider |
|---|---|---|
| `ECONNREFUSED` from UDP | Likely ICMP Port Unreachable for an earlier datagram | Check IP/port and service status; avoid rapid continuous retries |
| `ENETUNREACH` | No matching route to network | Check routes, VPN, interfaces; retry after path recovers |
| `EHOSTUNREACH` | Cannot reach destination host | Check host, gateway, firewall, and network state |
| `EMSGSIZE` | Datagram too large or exceeds path/socket limit | Reduce payload size, handle PMTU |
| `ETIMEDOUT` or no response | Likely application-layer or platform timeout | Enforce deadlines, inspect two-ended captures, and retry with backoff if safe |

Exact `errno` values and how the kernel maps ICMP to `errno` depend on the OS, version, and socket type. This table is a diagnostic guide, not a mandatory mapping table across all platforms.

## 15. Inspecting ICMP and UDP with Wireshark

When a UDP application reports errors, capture both the original UDP datagrams and any matching ICMP errors. Useful display filters:

~~~text
udp
icmp
icmpv6
icmp.type == 3
icmpv6.type == 1
~~~

Filter field names and detail visibility depend on the Wireshark version. When selecting an ICMP error:

1. Check the ICMP Type and Code.
2. Expand the quoted original packet inside the ICMP payload.
3. Check source/destination IP addresses of the original packet.
4. Check UDP source port and destination port if present in the quoted portion.
5. Correlate timestamps with when the application sent the datagram.
6. Identify the device that sent the ICMP and compare source/destination captures if possible.

For example, if you see UDP from `192.0.2.10:53000` to `198.51.100.20:9000`, followed by ICMP Destination Unreachable (Port Unreachable) quoting that exact packet, there is solid basis to link the error to the datagram sent to port `9000`.

If capturing only on the client, missing ICMP may mean the notification was filtered on the return path or the capture missed the packet. If capturing on the server, check whether the UDP datagram arrived and whether the server has a socket bound to the right address/port.

## 16. Practical Scenarios

### Sending UDP to a Port with No Listener

Client sends a datagram to server port `9000`. The server has no UDP socket bound to that port, so the OS may return ICMP Port Unreachable. The client receives `ECONNREFUSED` on a subsequent socket operation or through the error queue. Verify the service and port configuration before retrying.

### UDP Datagram Exceeding MTU

An application sends a large datagram over a VPN. A router or endpoint detects the packet cannot be forwarded within the MTU. With IPv4, the source may receive Fragmentation Needed; with IPv6, Packet Too Big. The application must shrink its payload or update PMTU to stop repeating oversized packets.

### Firewall Dropping ICMP

A UDP packet heads toward a destination network and is blocked by a firewall. The firewall sends no ICMP error or blocks returning ICMP. The application only sees a timeout. Two-sided packet captures and firewall logs distinguish policy drops from a missing listener.

### One Application Sending UDP to Multiple Servers

An unconnected socket sends to multiple addresses using `sendto()`. A returning ICMP error may belong to one specific destination. If the application only checks generic `errno` without tracking destination and send timestamps, it can misattribute the error to a different request. Linux `IP_RECVERR` with `recvmsg(MSG_ERRQUEUE)` retrieves the original destination metadata and ICMP error.

### `traceroute` Hiding a Hop

An intermediate router forwards UDP probes yet omits or rate-limits ICMP Time Exceeded. `traceroute` prints asterisks for that hop while subsequent hops still respond. That alone does not prove the router is dropping application traffic.

## 17. Common Misconceptions

- **UDP is always silent when the destination fails to receive a packet:** not entirely true. The IP stack can send an ICMP error, though delivery to the application is not guaranteed.
- **ICMP Port Unreachable is a UDP ACK:** false. It is an Internet-layer error notification, not confirmation that the payload was received by the application.
- **`sendto()` succeeding means the server received the datagram:** false. It usually only confirms the local kernel accepted the data for transmission.
- **Every operating system delivers UDP errors identically to Linux:** false. Asynchronous error reporting and error queues differ across platforms.
- **Receiving no ICMP means the port is open:** false. ICMP may be filtered, rate-limited, or lost on the return path.
- **ICMP errors make UDP retransmit automatically:** false. UDP has no standard retransmission mechanism; the application must decide.
- **Connected UDP has a handshake:** false. `connect()` on UDP only attaches a default peer in the socket API.
- **You can block all ICMP without affecting the network:** false. PMTUD and core IPv6 functions rely on specific ICMP messages.
- **ICMP errors authenticate server identity:** false. ICMP can be spoofed and should be treated as a network signal, not application authentication proof.

## 18. Key Takeaways

- ICMP and ICMPv6 report Internet-layer errors; the kernel can map errors back to the matching UDP socket.
- ICMP errors typically quote the original packet so the sender can identify the offending IP and UDP tuple.
- IPv4 Port Unreachable is typically Type 3, Code 3; IPv6 Port Unreachable is Type 1, Code 4.
- IPv4 Fragmentation Needed and IPv6 Packet Too Big supply vital data for Path MTU Discovery.
- UDP has no default handshake, ACK, or retransmission. ICMP errors do not make UDP a reliable protocol.
- ICMP errors can arrive asynchronously after `sendto()`; a later syscall can receive an error from a previous datagram.
- `SO_ERROR` reports pending errors; Linux `IP_RECVERR`/`IPV6_RECVERR` with `recvmsg(MSG_ERRQUEUE)` provide richer metadata.
- Connected UDP sets a default peer without a network handshake; unconnected UDP can send to many destinations and requires careful error correlation.
- ICMP can be filtered, rate-limited, or spoofed. Receiving no ICMP does not prove packet delivery succeeded.
- Applications must classify errors, enforce deadlines, and decide on retry/backoff, switching destinations, or shrinking payloads based on each error's semantics.

When a UDP application hits timeouts or socket errors, correlate ICMP Type/Code with the quoted original packet, determine which socket the error maps to, and inspect how the OS surfaces errors to the application. Distinguishing ICMP errors from application ACKs enables proper handling of Port Unreachable, routing errors, MTU limits, and silent network failures.
