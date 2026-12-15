# The Transport Layer in the OSI Model

In the **OSI and Protocols** chapter, the transport layer (**Layer 4**) solves a very practical question: when a computer runs multiple applications simultaneously, how is incoming network data delivered to the **right process**, and what can applications expect regarding how data is transferred? Understanding this layer is fundamental for analyzing TCP/UDP traffic, designing firewall rules, spotting attack indicators, and troubleshooting connectivity in secure networks.

After this lesson, you will be able to:

- Explain the position of the transport layer and distinguish its functions from the network and application layers.
- Read IP addresses, ports, protocols, and the tuple identifying a connection flow.
- Describe how TCP establishes connections, delivers data reliably, and manages flow and congestion control; compare this with UDP.
- Recognize how QUIC/HTTP/3 uses UDP and why TCP/UDP do not natively secure content.
- Use transport-layer information to build security rules, read packet captures, and isolate connection failures.

## 1. Where Does the Transport Layer Sit in the Network Model?

The OSI model has seven layers. The transport layer sits **above the network layer (Layer 3)** and **below the session layer (Layer 5)**. In practical TCP/IP implementations, applications typically use TCP or UDP socket APIs directly; mapping modern protocols onto seven OSI layers serves as a conceptual model.

| Layer / Component | Primary Responsibility | Examples |
| --- | --- | --- |
| Application (and upper-layer functions) | Defines message semantics, business logic, and application protocols | HTTP, DNS, SSH |
| **Transport – Layer 4** | Transfers data between processes, distinguishes ports; depending on protocol, may guarantee ordering, retransmission, and rate control | **TCP, UDP** |
| Network – Layer 3 | IP addressing and forwarding packets between networks | IPv4, IPv6, ICMP |
| Data link – Layer 2 | Transmits frames over a local link | Ethernet, Wi-Fi |

The **encapsulation** process can be visualized as follows:

```text
Application creates data (e.g., an HTTP request)
           ↓
Transport adds TCP/UDP info (source port, destination port, ...)
           ↓
Network adds IP header (source IP, destination IP, ...)
           ↓
Data link wraps into a frame for transmission across the link

Conceptual example: [Ethernet header][IP header][TCP header][Application data]
```

At the receiving end, layers strip encapsulation headers in reverse order. IP delivers packets to the **destination host**; transport ports enable the OS to dispatch data to the matching **socket/application**. Thus, two processes on the same host can use the network concurrently over independent connections.

> **Important boundary:** The transport layer does not validate whether an HTTP request's content is valid, and TCP/UDP do not automatically encrypt data. Authentication, authorization, and content protection must be handled by appropriate upper-layer protocols or security mechanisms.

## 2. Core Functions of the Transport Layer

### 2.1. Multiplexing and Demultiplexing with Ports

A **port** is a 16-bit integer from `0` to `65535` used to distinguish process communication endpoints. For instance, one server can expose HTTPS on TCP/443 and DNS on UDP/53 without mixing up the two services.

| IANA Port Group | Range | Common Usage |
| --- | --- | --- |
| System / Well-known | `0–1023` | Standard services such as DNS `53`, HTTP `80`, HTTPS `443` |
| User / Registered | `1024–49151` | Registered or configured services and applications |
| Dynamic / Private | `49152–65535` | Range commonly used for ephemeral ports; **actual ephemeral ranges are OS-configured** |

Port `0` has special meaning and is normally not used as a destination service port. **TCP and UDP have separate port spaces**: `TCP/443` and `UDP/443` are two distinct protocol endpoints.

A TCP connection is typically identified by a **5-tuple**:

```text
(source IP, source port, destination IP, destination port, transport protocol)

(192.0.2.10, 51520, 198.51.100.20, 443, TCP)
```

The addresses in this example belong to documentation ranges. The client uses ephemeral source port `51520` to connect to service TCP/443. A server can maintain thousands of concurrent TCP connections to port `443` because each has a distinct address/port combination. Stateful firewalls, NATs, load balancers, and monitoring tools commonly use 5-tuple-like metadata to track flows; **NAT can rewrite addresses or ports** as packets traverse the device.

### 2.2. Segmentation, Error Checking, and Transfer Management

- **Segmentation and reassembly:** TCP treats application data as a byte stream and splits it into TCP segments for transport. UDP carries individual messages as datagrams and preserves message boundaries upon delivery.
- **Checksum:** Both TCP and UDP include transmission error-detection checksums. Checksums detect corrupted bits, but do not replace cryptographic authentication and integrity protection.
- **Reliability and ordering:** TCP provides in-order delivery and retransmits lost segments when possible. UDP does not natively provide these guarantees.
- **Flow and congestion control:** TCP paces transmitted data based on receiver capacity and network conditions. UDP lacks built-in equivalents; applications or upper protocols must implement them if needed.

## 3. TCP: Connection-Oriented Protocol

**TCP (Transmission Control Protocol)** suits applications needing an **ordered byte stream** with loss recovery, such as SSH, many HTTPS connections, file transfers, or database communication.

TCP provides a logical **full-duplex** connection. TCP does not guarantee every send succeeds regardless of failures: under prolonged network outages, timeouts, or peer resets, the application still receives errors. Nor does TCP guarantee fixed latency or preserve boundaries across `send()` calls.

### 3.1. Three-Way Handshake

Before normal data exchange, both peers agree on initial sequence numbers and establish connection state:

```text
Client 192.0.2.10:51520                    Server 198.51.100.20:443
         |                                           |
         | ---- SYN, seq=x -----------------------> |
         | <--- SYN+ACK, seq=y, ack=x+1 ----------- |
         | ---- ACK, ack=y+1 ---------------------> |
         |                                           |
         |        TCP connection established         |
         | <---------- bidirectional data ---------> |
```

1. **SYN:** the client requests to open a connection, announcing its initial sequence number.
2. **SYN+ACK:** the server acknowledges the client's SYN and sends its own SYN.
3. **ACK:** the client acknowledges the server's SYN; both sides can now exchange data.

In practice, TCP also negotiates options like **MSS**, window scaling, and SACK when supported. On normal termination, each direction can close via **FIN/ACK**; **RST** indicates resetting, refusing, or aborting a connection in certain scenarios. The **TIME_WAIT** state prevents delayed segments from an old connection from confusing a new one; it does not mean a service is still active.

### 3.2. Sequence Numbers, ACK, and Retransmission

TCP numbers **bytes** in the stream. A cumulative ACK reports the **next expected byte**. For example, if the receiver has contiguously received 500 bytes starting at `seq=1000`, it can reply `ack=1500`. If a segment is lost, TCP detects it via timeout or ACK signals and retransmits. The **SACK (Selective Acknowledgment)** option lets the sender know which non-contiguous blocks arrived across a gap.

TCP preserves byte order for the application, which can cause **head-of-line blocking**: later bytes wait behind missing earlier bytes. Calls to `send()` and `recv()` have no 1-to-1 correspondence; applications must frame messages themselves, e.g., using length prefixes or delimiters.

### 3.3. Flow Control vs. Congestion Control

Two frequently confused mechanisms:

| Mechanism | Question Solved | Typical Signal |
| --- | --- | --- |
| **Flow control** | How much buffer space does the receiver still have available? | `rwnd` (receive window), advertised by the receiver |
| **Congestion control** | How much more traffic can the network carry without severe congestion? | `cwnd` (congestion window), adjusted by sender algorithms |

Unacknowledged data in flight is bounded by both windows (along with other constraints). Packet loss, rising latency, full buffers, or a small receive window can all throttle application throughput, so identify the actual cause before tuning parameters.

**MSS (Maximum Segment Size)** is the maximum TCP payload size in a segment announced by an endpoint, while **MTU** is the packet size limit on a link/path. For instance, with an Ethernet MTU of `1500`, a `20`-byte IPv4 header, and a `20`-byte TCP header (no options), MSS is typically `1460` bytes. Actual sizes depend on the path, IPv4/IPv6, extra headers, and protocol options; Path MTU issues can let handshakes succeed while large data transfers stall.

## 4. UDP: Connectionless Protocol

**UDP (User Datagram Protocol)** sends and receives **datagrams** without a TCP-style three-way handshake. The base UDP header is only **8 bytes** (source port, destination port, length, and checksum). UDP preserves datagram boundaries, but itself **does not guarantee** delivery, single delivery, ordering, or timing.

UDP fits applications needing low latency, short message exchanges, or custom transport logic layered on top. Examples:

- **Traditional DNS** typically uses UDP/53 for standard queries; TCP/53 is also used for truncated responses, zone transfers, or other deployments.
- **Real-time traffic** such as voice or online gaming may prefer fresh updates over retransmitting stale data; application protocols must handle jitter, loss, and rate adaptation.
- **QUIC** runs over UDP, providing advanced features such as secure connections, multiplexed streams, and loss recovery. Thus, **an application using UDP does not mean it lacks reliability mechanisms**.

### TCP vs. UDP Comparison

| Criterion | TCP | UDP |
| --- | --- | --- |
| Communication style | Connection-oriented | Datagram-based, no TCP-style connection |
| Application data unit | Byte stream, no message boundaries | Datagram, preserves message boundaries |
| Setup | TCP handshake before normal data | No handshake at the UDP layer |
| Ordering & retransmission | Sequencing, ACKs, retransmission | Not natively provided |
| Flow/congestion control | Built into TCP | Not built into UDP |
| Minimum header | 20 bytes | 8 bytes |
| Content security | Unencrypted | Unencrypted |
| Examples | SSH, HTTP/1.1 and HTTP/2 over TCP | Standard DNS, some real-time services, QUIC |

**You cannot conclude UDP is always faster than TCP:** application completion time also depends on traffic type, RTT, packet loss, handshake count, upper-layer algorithms, link quality, and infrastructure configuration.

## 5. QUIC, TLS, and HTTP/3: Getting Layer Boundaries Right

In modern networking, protocol names do not always map cleanly to a single OSI layer. Two common HTTPS stacks are:

```text
HTTP/1.1 or HTTP/2
        ↓
       TLS
        ↓
    TCP / 443
        ↓
        IP

HTTP/3
   ↓
 QUIC (integrates TLS 1.3, supports multiple streams)
   ↓
 UDP / 443
   ↓
   IP
```

QUIC runs atop UDP while adding TLS 1.3 authentication/encryption, connection management, congestion control, and retransmission for reliable streams. Independent streams avoid cross-stream head-of-line blocking that TCP causes for HTTP/2 on packet loss. QUIC also uses a **connection ID** to help preserve connections across certain network address changes; flow identification therefore does not rely solely on the 5-tuple.

**TLS** protects application data from eavesdropping or tampering in transit when properly configured and verified. TLS over TCP, **DTLS** over UDP, and QUIC's integrated protection address requirements distinct from TCP/UDP checksums. Do not force TLS into a single OSI layer when describing real-world systems.

## 6. Transport Layer in Network Security Architecture

Layer 4 is a primary enforcement point for **firewalls, IDS/IPS, NAT devices, load balancers, and traffic monitoring**. Still, addresses and ports express only part of traffic intent; application policies must also govern identity, protocol compliance, and content.

### 6.1. Stateful Firewalls and Connection Tracking

A **stateless firewall** evaluates packets solely on per-packet fields such as source/destination IP, protocol, ports, and TCP flags. A **stateful firewall** maintains a state table or *connection tracking* to recognize whether a packet belongs to a previously permitted flow.

Example policy for a web server inside a protected network:

| Direction | Conceptual Rule | Purpose |
| --- | --- | --- |
| Client → web server | Allow TCP to port `443` from authorized zones | Serve HTTPS over TCP |
| Client → web server | Allow UDP to `443` only if actively deploying HTTP/3 | Support QUIC when intended |
| Web server → client | Allow return traffic belonging to permitted connections/flows | Avoid overly broad outbound rules |
| Admin network → server | Allow SSH TCP/22 only from designated admin IPs/networks | Minimize administrative attack surface |

With TCP, devices can track handshake and connection states. With UDP, firewalls do not see SYN/FIN flags; they typically **maintain temporary state based on traffic and timeouts**, requiring careful timeout and response policy choices. Even when allowed by a firewall, a connection may still fail at DNS, routing, TLS, application auth, or the target service itself.

### 6.2. Common Threats and Defenses

| Phenomenon / Risk | Transport-Layer Relevance | Defensive Direction |
| --- | --- | --- |
| **TCP SYN flood** | High volume of connection requests strains connection tables, queues, and server resources | Context-aware rate limiting, SYN cookies where suitable, load balancing/DDoS mitigation, backlog monitoring |
| **UDP flood / reflection-amplification** | High UDP traffic or abused responder replies saturate links; often involves spoofed source IPs | Block IP spoofing at the edge, restrict public responder services, filter/rate-limit traffic, upstream DDoS protection |
| **Port scanning & exposed services** | Unnecessary open ports enlarge the attack surface | Listening port inventory, least privilege, network segmentation, logging and alerting |
| **Firewall/NAT state exhaustion** | Excessive flows or poorly tuned timeouts fill tracking tables | Monitor table utilization, tune limits/timeouts carefully, distribute load, filter at the perimeter |
| **Unencrypted data transfer** | TCP/UDP headers provide neither confidentiality nor app authentication | Use TLS/DTLS/QUIC, validate certificates, enforce proper cipher and access controls |

Layer 4 controls should be paired with DNS protection, segmentation, IDS/IPS, and application-layer policies. For instance, permitting TCP/443 does not guarantee all traffic on that port is legitimate HTTPS; conversely, encrypted HTTPS connections can still carry malicious application requests.

## 7. Traffic Analysis and Troubleshooting

When an application reports *unable to connect*, isolate the fault by layer instead of jumping to conclusions from one signal. A **successful ping** mainly confirms an ICMP/IP exchange; it does not prove TCP/443 or UDP/443 is reachable, nor that the application works.

### 7.1. Inspecting Sockets on a Host

Examples on **Linux**, in an environment you are authorized to inspect/administer:

```bash
# View listening TCP sockets with ports and bind addresses.
ss -lnt

# View UDP sockets and ports in use.
ss -lun

# View TCP connections and states (ESTAB, SYN-SENT, TIME-WAIT, ...).
ss -tan

# Capture up to 30 packets matching TCP/UDP port 443 for analysis.
# Run only on authorized hosts/networks; capture permissions may require sudo.
sudo tcpdump -ni any -c 30 '(tcp port 443 or udp port 443)'
```

On Windows, PowerShell can inspect TCP endpoints with `Get-NetTCPConnection` and UDP endpoints with `Get-NetUDPEndpoint`. Remember that `0.0.0.0:443` (or the IPv6 wildcard address) usually means the process listens across interfaces, whereas `127.0.0.1:443` listens only on IPv4 loopback.

In **Wireshark**, useful *display filters* include:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.port == 443
udp.port == 443
udp.port == 53
```

Filtering by `tcp.port`/`udp.port` reflects only the port number; identifying the actual application protocol requires inspecting payload or authorized metadata. Encrypted application data is typically unreadable in standard packet captures.

### 7.2. Reading Wire Signals

| Observation | Possible Meaning | Next Verification Step |
| --- | --- | --- |
| Client retransmits SYN with **no SYN+ACK** | TCP handshake incomplete; possible packet loss, wrong route, firewall drop, unresponsive server | Capture at both ends if permitted; check routes, ACLs, firewalls, service status |
| **RST** seen on connection attempt | Peer or middlebox rejected/reset the session | Identify RST source, verify listening service and connection policy |
| TCP handshake finishes, application still fails | Issue may lie in TLS, app protocol, certificates, or backend | Check TLS handshake, server logs, application responses |
| Many retransmissions, rising RTT, low throughput | Packet loss/congestion, unstable link, or other issues | Inspect both directions, RTT metrics, receive window, network path |
| Outbound UDP packet with no reply | UDP has no connection ACK; target may be silent, filtered, or service disabled | Cross-check receiver capture, firewall/NAT timeouts, server config |

A capture at a single point only shows **what is visible at that point**. For example, seeing no SYN+ACK at the client does not prove a firewall dropped it: the server might never have received the SYN, the reply might have dropped on the return path, or the capture missed packets.

### 7.3. Practical Scenario: Ping Works, HTTPS Fails

Suppose client `192.0.2.10` accesses `https://example.com` and analysis shows destination `198.51.100.20`. Ping replies succeed, yet the browser times out.

1. **Verify destination:** confirm DNS resolution returns the expected IPv4/IPv6 addresses.
2. **Observe TCP/443:** if SYNs are sent without SYN+ACK, inspect listening ports, routes, ACLs, stateful firewalls, and server-side captures.
3. **If TCP reaches ESTABLISHED:** inspect the TLS handshake and service logs; do not blame TCP for certificate or HTTP errors.
4. **If the browser tries HTTP/3:** also watch UDP/443. When QUIC is unavailable, fallback to HTTP/2 or HTTP/1.1 over TCP depends on client, server, and actual configuration.
5. **Review security policies:** verify rules permit the exact IP, port, protocol, and return traffic; open only traffic needed by the architecture.

This scenario shows the value of separating **IP reachability**, **transport establishment**, **encryption setup**, and **application request handling**.

## 8. Mistakes to Avoid

1. **"TCP is more secure than UDP because it has ACKs."** ACKs and checksums do not prove identity or protect data from eavesdropping; cryptographic controls are needed.
2. **"TCP delivers each message exactly as the app sent it."** TCP is a byte stream. Applications must frame their own messages.
3. **"UDP is always unreliable at every layer."** UDP lacks built-in delivery guarantees, but upper protocols like QUIC can implement reliability.
4. **"Opening port 443 enables all HTTPS."** HTTPS over TCP/443 and HTTP/3 over QUIC/UDP/443 are distinct paths; firewall policies must reflect actual needs.
5. **"A ping reply means service ports are open."** ICMP, TCP, and UDP are governed by separate policies and states.
6. **"No UDP response definitely means the port is closed."** UDP has no handshake or ACK; logs, two-sided captures, or app behavior are needed to distinguish causes.

## 9. Takeaways and Application

The transport layer bridges application requirements and IP forwarding. **Ports** route data to the right process; **TCP** adds an ordered byte stream, acknowledgments, retransmission, and pacing; **UDP** provides minimal datagrams so upper protocols can choose their own handling. **QUIC** is a major example of modern transport built over UDP with integrated security.

In network security work, read every flow by **source/destination IP, source/destination port, protocol, state, and timestamp**; then correlate with topology diagrams, firewall rules, logs, and application behavior. Layer-by-layer analysis pinpoints failures accurately and enforces appropriate defenses without over-permissive access.
