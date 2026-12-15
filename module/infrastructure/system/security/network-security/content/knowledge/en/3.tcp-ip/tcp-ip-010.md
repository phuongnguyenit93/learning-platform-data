# Connection State in TCP/IP

> **Chapter:** TCP IP  
> **Module:** SECURITY_NETWORK_SECURITY — Network Security  
> **Topic:** TCP connection lifecycle, endpoint state machines, stateful tracking in firewalls/NAT, and applications in monitoring, traffic analysis, and network defense.

An HTTPS request can fail even when the client resolves DNS correctly and routers have a path to the server. Causes can include an incomplete TCP handshake, a closed connection, a full firewall state table, or an application holding sockets it should have released. Pinpointing the exact failure requires understanding **connection state**: the state each component maintains about a connection at every stage.

In **SECURITY_NETWORK_SECURITY**, this concept connects directly to *stateful firewalls*, NAT, VPNs, IDS/IPS, network segmentation, intrusion monitoring, and cloud architecture. Crucially, **TCP endpoints**, **network flow-tracking devices**, and **applications** can view the same connection through different state models.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how TCP maintains state for reliable delivery and identify a connection by addresses, ports, and protocol.
2. Describe the **three-way handshake**, closing via **FIN/ACK**, the role of **RST**, and the meaning of key TCP states.
3. Distinguish **CLOSED, LISTEN, SYN-SENT, SYN-RECEIVED, ESTABLISHED, FIN-WAIT-1, FIN-WAIT-2, CLOSE-WAIT, CLOSING, LAST-ACK, TIME-WAIT**.
4. Distinguish a host's TCP state machine from **NEW, ESTABLISHED, RELATED, INVALID** states in connection tracking systems.
5. Analyze security scenarios such as SYN floods, state-table exhaustion, forged RSTs, timeouts, and asymmetric return paths.
6. Use basic observation tools to isolate connection faults before modifying configuration.

## 2. How Is a TCP Connection Identified?

TCP (*Transmission Control Protocol*) is a connection-oriented transport protocol. Before normal data exchange, both endpoints establish state via a handshake. During transmission, each side maintains sequence numbers, acknowledgment numbers, receive windows, buffers, timers, and open/close state.

A connection between two endpoints is commonly distinguished by a **4-tuple**:

| Component | Example | Meaning |
|---|---|---|
| Source IP | 10.10.10.25 | Client address |
| Source port | 51514 | Client *ephemeral port* |
| Destination IP | 10.20.30.50 | API server address |
| Destination port | 443 | HTTPS service port |

With the **TCP protocol**, many network systems refer to this flow descriptor as a **5-tuple**: source IP, source port, destination IP, destination port, and protocol. Return traffic reverses the source/destination pairs. NAT mechanisms may rewrite one or more fields across network segments while maintaining mappings so replies return to the matching flow.

**Do not confuse a connection with an application request.** A single TCP connection can carry multiple HTTP requests via HTTP keep-alive; HTTP/2 further multiplexes multiple streams over one connection. Conversely, one user session can span multiple TCP connections. The **ESTABLISHED** state only describes TCP state at one endpoint—it does not prove the user is logged in or API authorization succeeded.

### 2.1. Where Is State Stored?

Each participant keeps its own state:

- **Client:** OS tracks sockets sending SYN, established, waiting for FIN, or closed.
- **Server:** a listening socket remains in LISTEN; each accepted connection has its own state. Depending on OS and implementation, pending handshake state may reside in separate structures.
- **Firewall/NAT:** may hold flow-tracking entries, timeouts, traffic direction, and address translation info. This is **middlebox state**, not an exact mirror of an endpoint's TCP state machine.
- **Application:** tracks login sessions, transactions, TLS, or HTTP state independently of TCP state.

There is no "single network-wide state" updated instantaneously across all devices. Views can diverge during packet loss, route changes, timeouts, or when a middlebox does not observe both directions.

## 3. Connection Establishment: TCP Three-Way Handshake

Suppose client **10.10.10.25:51514** wants to connect to **10.20.30.50:443**. Port 443 is commonly used for HTTPS, yet this is still the TCP handshake before the parties exchange TLS messages over that connection.

~~~mermaid
sequenceDiagram
    participant C as Client 10.10.10.25:51514
    participant S as Server 10.20.30.50:443
    Note over C: CLOSED → SYN-SENT
    Note over S: LISTEN
    C->>S: SYN, Seq=x
    Note over S: SYN-RECEIVED
    S-->>C: SYN + ACK, Seq=y, Ack=x+1
    Note over C: ESTABLISHED
    C->>S: ACK, Ack=y+1
    Note over S: ESTABLISHED
    C->>S: Application data after setup
~~~

### Step 1 — Client Sends SYN

The app invokes a connect operation (e.g., `connect()` on a socket). The TCP client selects an *Initial Sequence Number (ISN)* and sends a packet with the **SYN** flag. Client state transitions from **CLOSED** to **SYN-SENT**.

The server normally has a socket in **LISTEN** to accept new connections. Upon receiving a valid SYN, the server allocates or records pending handshake state, chooses its own ISN, and replies. Exact storage depends on OS, backlog settings, and SYN flood defenses.

### Step 2 — Server Returns SYN + ACK

The server sends **SYN, ACK**: both requesting synchronization of its sequence number and acknowledging the client's SYN. Server state moves to **SYN-RECEIVED** (displayed as `SYN-RECV` in some OS tools).

In the simple example, SYN occupies one position in the TCP sequence space, so the server's ACK confirms `x + 1`. The server's SYN must also be acknowledged by the client.

### Step 3 — Client Sends ACK

Upon receiving a valid SYN + ACK, the client sends ACK confirming `y + 1` and transitions to **ESTABLISHED**. After receiving that valid ACK, the server also moves to **ESTABLISHED**.

**State on both sides does not change simultaneously.** The client may already be ESTABLISHED while the final ACK is still in flight toward the server. Packet loss or retransmissions can leave states temporarily out of sync.

### 3.1. What Does the Handshake Confirm?

The three-way handshake synchronizes initial sequence numbers and confirms the network path can exchange required control packets in both directions. TCP can also negotiate options such as **MSS**, **window scaling**, and **SACK permitted** in SYN/SYN+ACK when supported.

This process **does not authenticate user identity**, **does not encrypt data**, and **does not verify API permissions**. For HTTPS, the TLS handshake follows after the TCP connection forms (barring specialized optimizations); TLS authenticates endpoints and establishes cryptographic protection, while the app enforces business authentication and authorization.

### 3.2. What Happens If a Handshake Packet Is Lost?

- **SYN never reaches server:** client may retransmit SYN per timeout mechanics; connection may eventually fail.
- **SYN + ACK is lost:** server may retransmit SYN + ACK while holding pending state; client has received no reply and has not completed setup.
- **Final ACK is lost:** both sides may temporarily hold differing states. Server may resend SYN + ACK; client re-acknowledges per TCP rules.
- **One-way firewall block:** one side repeatedly waits for a reply; inspecting captures only at the client makes it easy to blame a broken server.

Retransmission counts and timers are TCP stack and config details; no single fixed timeout applies to every OS or network.

## 4. States in the TCP State Machine

Modern TCP specifications describe **11 typical states**. They reflect the connection progress of **one endpoint**, so at the same instant client and server can be in different states.

| State | Practical Meaning | Commonly Seen When |
|---|---|---|
| **CLOSED** | No active connection state exists at the endpoint | Before connecting or after connection cleanup |
| **LISTEN** | Server-side socket awaiting incoming connection requests | Service opens a port to accept connections |
| **SYN-SENT** | Sent SYN, waiting for a matching reply | Client initiates `connect()` |
| **SYN-RECEIVED** | Received SYN and sent SYN + ACK, awaiting handshake completion | Server is processing connection open; can also appear in simultaneous open |
| **ESTABLISHED** | TCP connection established; data can be sent and acknowledged | Normal application exchange |
| **FIN-WAIT-1** | Sent FIN to close sending direction, awaiting ACK for FIN and/or peer's FIN | Endpoint initiates close |
| **FIN-WAIT-2** | Own FIN acknowledged, waiting for peer to send FIN | One side has closed its send direction |
| **CLOSE-WAIT** | Received FIN from peer and acknowledged; local app hasn't closed its send side yet | Peer initiated close; local app still finishing/closing |
| **CLOSING** | Both sides nearly simultaneously sent FIN, awaiting ACK for own FIN | Simultaneous close |
| **LAST-ACK** | Sent FIN after receiving peer's FIN, awaiting final ACK | Endpoint responds to peer's close request |
| **TIME-WAIT** | Completed normal close path and holding state for a safe interval | Side sending the final ACK in a typical active close |

Display names vary: `SYN-RECV` instead of SYN-RECEIVED, `FIN-WAIT-1` or `FIN-WAIT1`, `TIME-WAIT` or `TIME_WAIT`. When reading tool output, know your OS and data source.

### 4.1. Abbreviated State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: Passive open
    CLOSED --> SYN_SENT: Active open / send SYN
    LISTEN --> SYN_RCVD: Receive SYN / send SYN+ACK
    SYN_SENT --> ESTABLISHED: Receive SYN+ACK / send ACK
    SYN_RCVD --> ESTABLISHED: Receive final ACK
    ESTABLISHED --> FIN_WAIT_1: Local close / send FIN
    ESTABLISHED --> CLOSE_WAIT: Receive FIN / send ACK
    FIN_WAIT_1 --> FIN_WAIT_2: Receive ACK of FIN
    FIN_WAIT_1 --> CLOSING: Receive FIN before ACK of own FIN
    FIN_WAIT_1 --> TIME_WAIT: Receive FIN+ACK completing close
    FIN_WAIT_2 --> TIME_WAIT: Receive FIN / send ACK
    CLOSING --> TIME_WAIT: Receive ACK of own FIN
    CLOSE_WAIT --> LAST_ACK: Local close / send FIN
    LAST_ACK --> CLOSED: Receive ACK of own FIN
    TIME_WAIT --> CLOSED: TIME-WAIT timer expires
~~~

This diagram focuses on common branches and omits cases such as **simultaneous open**, aborted handshakes, retransmissions, RST, system errors, or timeout transitions. In practice, packet processing must also satisfy sequence/ACK checks and TCP validation rules.

### 4.2. Common Misconceptions

**LISTEN is not ESTABLISHED.** An app may listen on port 443 with zero connected clients. The LISTEN socket and specific connected sockets are distinct objects.

**SYN-RECEIVED does not automatically mean an attack.** It is a valid handshake stage; what warrants attention is an abnormal count or lingering duration compared to baseline traffic and server capacity.

**CLOSE-WAIT differs from TIME-WAIT.** CLOSE-WAIT usually indicates the local app received a close request yet has not closed its socket in application code. TIME-WAIT is a normal safety state after orderly teardown, not a leak by default.

**ESTABLISHED does not prove a connection is still usable.** The peer may have lost power or the link may have severed without local notification or a send/timeout occurring yet to detect it.

## 5. Closing Connections: FIN, ACK, RST, and TIME-WAIT

TCP is a **full-duplex** byte stream: each sending direction can close independently. One side sends **FIN** to declare it will send no more data in that direction; the other side can keep sending data until it also closes its sending direction.

### 5.1. Normal Bidirectional Close

Suppose the client actively closes first and the server closes afterward:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Previously both ESTABLISHED
    C->>S: FIN
    Note over C: FIN-WAIT-1
    S-->>C: ACK of FIN
    Note over S: CLOSE-WAIT
    Note over C: FIN-WAIT-2
    Note over S: App finishes remaining work then closes
    S-->>C: FIN
    Note over S: LAST-ACK
    C->>S: ACK of FIN
    Note over C: TIME-WAIT
    Note over S: CLOSED
    Note over C: Wait safe duration then CLOSED
~~~

This is often described as **four messages**, though in practice ACK and FIN can be combined into a single segment when suitable. The number of segments on the wire is not always four.

### 5.2. Why Is TIME-WAIT Needed?

TIME-WAIT handles delayed segments from an old connection and allows resending the final ACK if the peer retransmits FIN after missing the ACK. In classic TCP models, the wait relates to **2 × MSL** (*Maximum Segment Lifetime*)—an interval bounding how long a segment can live in the network.

TIME-WAIT duration and entry management **depend on the TCP stack/OS**. Never take a number observed on System A and assume it applies universally. Nor should you arbitrarily shorten or disable TIME-WAIT just to shrink `TIME-WAIT` counts; doing so can compromise safety when reusing connections.

TIME-WAIT normally appears on the side completing active close and sending the final ACK. If both sides close nearly simultaneously, state transitions differ and both sides can enter TIME-WAIT.

### 5.3. RST vs. FIN

**RST** (*Reset*) is used to reject or abruptly terminate a connection by resetting state rather than completing orderly teardown with FIN. For instance, connecting to a port with no listening process may receive RST from the destination host unless a different packet-filtering policy applies.

Valid RSTs must pass TCP validation rules, particularly matching sequence numbers with connection state. Seeing a packet with the RST flag in a capture **is not enough** to prove the endpoint accepted the reset.

| Characteristic | Closing via FIN | Closing via RST |
|---|---|---|
| Intent | Orderly end of one transmit direction and coordinated two-way close | Reset or reject a connection |
| In-flight data | Designed to finish stream and deliver pending data per TCP | Unprocessed data may be lost or undelivered to the app |
| Signals | FIN, ACK; states FIN-WAIT, CLOSE-WAIT, LAST-ACK, TIME-WAIT | RST; connection may abort immediately if reset is accepted |
| When investigating | Check who closed first and whether local app finished closing | Check sender, valid sequence, firewall/LB policies, and app logs |

### 5.4. Half-Close and "Half-Open" Are Not the Same

**Half-close** is a valid state where one side has sent FIN, stopping transmission in its direction, while still able to receive data from the peer. For example: the client finishes uploading content and signals end-of-send, while the server still returns the response.

The term **half-open connection** is used in multiple ways in literature:

- In security/SYN floods, it typically refers to a connection request **that has not completed the three-way handshake**, e.g., the server awaiting the final ACK.
- In TCP fault descriptions, it sometimes refers to one endpoint believing a connection still exists while the peer lost state due to crash/restart or network outage.

Therefore, when reporting incidents, use exact state names like `SYN-RECEIVED`, `ESTABLISHED`, or `CLOSE-WAIT` along with the observation point, rather than writing "half-open" without explanation.

## 6. Timers and State Maintenance Mechanisms

TCP does not transition solely on SYN/FIN/RST flags. Timers and feedback also govern connection availability.

| Mechanism | Problem Solved | Common Observations |
|---|---|---|
| **Retransmission timeout (RTO)** | Resend unacknowledged data/control segments | Repeated SYNs or retransmissions, increased latency, possible timeout |
| **Idle/application timeout** | Cap inactivity per service or proxy policy | Endpoint/proxy closes idle connections |
| **TCP keepalive** | Probe whether an idle peer is still alive | Probes sent after idle period; OS/config-dependent and often disabled |
| **TCP user timeout** | Cap how long sent data can go unacknowledged per stack/API | App detects stalled connection even when socket was ESTABLISHED |
| **FIN/close timeout** | Prevent holding orphaned/closing states indefinitely | Entries lingering in FIN-WAIT-2 or other states per stack policy |
| **TIME-WAIT timer** | Hold post-close state to catch late segments/retransmissions | Many TIME-WAIT entries in services with high short-connection churn |

Exact thresholds and behavior vary by OS, version, resources, and socket options. **Without keepalive, network failures are not detected immediately.** An idle connection sending/receiving nothing can look alive while the physical link is down.

### 6.1. Why Can Ephemeral Ports Run Out?

Clients typically use an ephemeral source port when connecting to a server. If an application opens huge numbers of connections rapidly, leaks sockets, or constantly opens/closes to the same target set, it can hit limits on available source ports, connection counters, or OS resources.

To improve this, find the root cause: is the app opening redundant connections, lacking proper pooling/keep-alive, or is the server failing to reply and close properly? TIME-WAIT is a signal to interpret in the **context of total traffic and resource limits**, not automatically the culprit.

## 7. TCP State vs. Firewall Connection Tracking State

**These are two distinct concepts.** The TCP state machine describes socket lifecycle at an endpoint. A stateful firewall or NAT maintains a **connection tracking table** (*conntrack*) recording observed flows to enforce policy and handle reply traffic.

In the Linux Netfilter ecosystem, common conntrack labels used in rules include:

| Conntrack State | Meaning in Connection Tracking | Notes |
|---|---|---|
| **NEW** | Packet classified as starting a flow / not yet seeing required reply, per protocol and config | Not strictly synonymous with TCP `SYN-SENT` or only a SYN packet |
| **ESTABLISHED** | Tracking system sees valid bidirectional flow activity or treats it as established per its rules | Not proof an API authenticated a user; does not always match endpoint TCP ESTABLISHED timing |
| **RELATED** | New flow determined by the tracker to relate to an existing tracked flow, e.g., certain ICMP errors or protocol helpers | Does not mean any two connections between the same IPs are automatically RELATED |
| **INVALID** | Packet lacks valid state per tracking logic or mismatches active context | Can stem from malformed packets, missing state, timeouts, or asymmetry; investigate before assuming attack |
| **UNTRACKED** | Packet configured to bypass connection tracking on some systems | Appears only where platform/policy supports and configures it |

A conntrack entry may also display *protocol-specific* sub-states such as `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `FIN_WAIT`, `TIME_WAIT` in inspection tools. These **do not replace** generic rule match labels like `ct state established`, nor do they map 1:1 with socket states at both endpoints.

### 7.1. How Does a Stateful Firewall Allow Return Traffic?

Suppose the intended policy is:

1. Clients in the app network may **initiate** TCP to API:443.
2. The firewall creates a conntrack entry when matching the flow and evaluating rules.
3. When replies return from the API, the firewall recognizes them as belonging to the tracked flow and permits reply traffic per policy.
4. Upon FIN/RST or timeout, the entry updates/expires per device tracking rules.

A **logical policy** description:

~~~text
IF packet is part of tracked ESTABLISHED or permitted RELATED traffic
    THEN allow according to zone and policy
ELSE IF packet starts an allowed NEW flow
    THEN allow and track
ELSE
    THEN deny and record suitable counters
~~~

This is not a complete firewall configuration. Real rules also depend on **zones/interfaces, direction, NAT, rule order, protocol type, and ingress/egress policies**. Required ICMP for network health (such as messages supporting path MTU discovery) must also be accounted for when building policies.

**Common mistake:** assuming that having an `ESTABLISHED,RELATED` rule guarantees all replies always pass. If the state table is cleared, timeouts expire, or return packets take a different device that never saw the initial flow, the firewall can fail to recognize the flow and drop packets.

### 7.2. NAT Needs State to Forward Replies

Suppose internal host **10.10.10.25:51514** accesses **203.0.113.20:443** via a NAT gateway with public IP **198.51.100.5**. The device creates a mapping:

~~~text
Before NAT: 10.10.10.25:51514   -> 203.0.113.20:443 (TCP)
After NAT:  198.51.100.5:62010 -> 203.0.113.20:443 (TCP)
Reply:      203.0.113.20:443    -> 198.51.100.5:62010
                           NAT translates back to 10.10.10.25:51514
~~~

Public IPs in the example come from documentation blocks (**198.51.100.0/24**, **203.0.113.0/24**) and do not represent live endpoints. Port `62010` is illustrative: NAT port selection varies by algorithm and active mappings.

When an entry expires or disappears due to device error or unsynchronized failover, replies lose their mapping. Thus **NAT timeouts, load balancer timeouts, and firewall policies** are critical when diagnosing connections that "drop after sitting idle."

### 7.3. Asymmetric Routing

If outbound packets cross Firewall A while return packets cross Firewall B, B may have no state for the flow initiated through A. Depending on devices, session-sync architecture, inspection mode, and policy, replies may be dropped.

~~~mermaid
flowchart LR
    C["Client"]
    FWA["Firewall A<br/>Sees SYN, creates state"]
    S["Server"]
    FWB["Firewall B<br/>No matching entry"]
    C -->|"SYN / request"| FWA --> S
    S -->|"SYN+ACK / response"| FWB
    FWB -. "May DROP" .-> C
~~~

Design remedies include keeping bidirectional paths symmetric, synchronizing state where platforms support it, adjusting routing, or placing topology-aware control points. **Do not disable stateful inspection just to paper over a routing bug** without assessing security impact.

## 8. Connection State in VPNs, Cloud, and Applications

### 8.1. VPNs and Connections Inside Tunnels

**VPN tunnel state** and **TCP connection state inside the VPN** are separate. IKE/IPsec or other VPN protocols maintain their own session/key/tunnel states; a tunnel reporting "up" does not prove every TCP flow inside it works. The VPN path may exist while a remote firewall blocks TCP/443, MTU breaks packets, or the destination service is not listening.

A TCP packet inside a tunnel may appear to an outer firewall solely as encrypted traffic. Observing inner TCP flags/state requires placing sensors after decryption or where traffic is plaintext.

### 8.2. Cloud Security Groups and Load Balancers

Cloud platforms often offer security groups/stateful filtering: allowing initiated connections per rules while handling return flows via platform state. Yet **tracking capabilities, special rules, timeouts, and rule-change behavior depend on provider and service type**.

A load balancer or proxy can terminate the client TCP connection and open **a separate TCP connection** to the backend:

~~~mermaid
flowchart LR
    C["Client<br/>TCP connection A"]
    LB["Load balancer / reverse proxy<br/>Two independent socket states"]
    APP["Backend API<br/>TCP connection B"]
    C <-->|"A: Client ↔ LB"| LB
    LB <-->|"B: LB ↔ Backend"| APP
~~~

A client connection in ESTABLISHED **does not guarantee** the backend connection is ESTABLISHED. When troubleshooting, separately check timeouts, RSTs, health checks, and logs for each leg, as well as whether TLS terminates at the proxy or passes through.

### 8.3. TCP Is Not the Whole Application State

| Layer | Example State | What It Proves |
|---|---|---|
| **TCP** | ESTABLISHED | Endpoint finished TCP handshake as observed at that endpoint |
| **TLS** | Handshake succeeded | TLS channel established per applied auth/crypto policy |
| **HTTP** | Request pending, 200, 401, 403, 503 | Protocol/application processing result |
| **Identity** | Valid or expired session/token | Evidence about principal and session |
| **Business** | Whether order belongs to current customer | Permission and conditions to act on specific data |

For example, `ss` shows ESTABLISHED yet the client gets **HTTP 403**: TCP connectivity likely succeeded; inspect authentication/authorization, API policy, or WAF rather than adjusting routing.

### 8.4. How Do UDP and QUIC Differ from TCP?

**UDP has no TCP handshake state machine** with SYN-SENT, ESTABLISHED, or TIME-WAIT states. Still, firewalls/NAT can create conntrack entries for observed UDP flows with policy-based timeouts. Therefore, an "ESTABLISHED" label on a UDP firewall entry does not mean UDP performed a TCP handshake.

**QUIC** runs over UDP while maintaining its own connection state, authentication, and encryption at the QUIC/TLS protocol layer; QUIC does not use TCP's SYN, SYN+ACK, ACK packets. When investigating HTTP/3, use QUIC-capable telemetry rather than looking only for TCP socket states.

## 9. Threats Targeting Connection State

Tracking connection state helps stop anomalous traffic, yet simultaneously introduces **finite resources** an attacker can pressure.

| Scenario | Related State / Signals | Potential Impact | Defenses |
|---|---|---|---|
| **SYN flood** | Many SYN requests; server pending handshake state grows, SYN/ACK retransmits | Fills queues/structures for new connections; resource exhaustion | SYN cookies where appropriate, SYN proxy, rate limits, edge DDoS protection |
| **Conntrack table exhaustion** | Entries/utilization near limit; table full/drop alerts | New legitimate connections dropped or state lost | Rate limit new traffic, capacity planning, tune timeouts per need, scale and monitor |
| **App holds sockets after FIN** | Many lingering CLOSE-WAIT sockets on server | Exhausts file descriptors/sockets, may halt accepting connections | Fix socket close paths, app timeouts, monitor fds and socket counts |
| **Spoofed or abnormal RSTs** | Unexpected RST spikes, sessions terminated | Disrupts connections if RST is accepted by endpoints | Validate RST source and sequence, anti-spoofing, protect paths, monitor |
| **Idle connection forgotten by middlebox** | Conntrack/NAT/LB times out while endpoint thinks ESTABLISHED | Connection "hangs," next send fails | Align timeouts, appropriate keepalive, controlled app retry/backoff |
| **Excessive short-lived connections** | Huge TIME-WAIT counts, high open/close rate | Socket, source port, CPU, or NAT state pressure depending on architecture | Connection pooling, proper HTTP reuse, fix churn bugs, capacity sizing |
| **Slow client at HTTP layer** | TCP stays ESTABLISHED while request finishes very slowly | Ties up app workers/buffers/resources | HTTP read/write timeouts and resource limits, reverse proxy, rate limiting |

These signals **do not by themselves prove an attack**. For example, rising TIME-WAIT can be normal during high short-connection traffic; rising SYN-RECEIVED can stem from return-path packet loss. Correlate baselines, bandwidth, handshake completion ratios, resources, and multi-layer logs.

### 9.1. Which Stage Does a SYN Flood Exploit?

SYN floods typically generate numerous connection-start requests without completing normal handshakes. Servers or middleboxes may retain pending state/counters while awaiting ACKs, degrading service for real clients.

**SYN cookies** allow some TCP stacks to avoid allocating full pending state for every SYN when enabled. However, this is not a complete DDoS cure: inbound bandwidth, firewall/LB throughput, CPU, and other resources can still saturate. Mechanisms and limits vary by platform.

### 9.2. Why Do Stateful Firewalls Still Need DoS Protection?

To filter by state, devices create and look up entries per flow. If each flow consumes memory/CPU, huge rates of new connections can fill tables, raise processing cost, or evict valid entries early.

In design, monitor **connection rate**, **concurrent connections**, **table utilization**, **drops**, **latency**, and device throughput together. Simply increasing table capacity addresses only part of the issue; edge filtering, rate limits, and source/zone quotas usually must work together.

### 9.3. IDS/IPS Must See the Right Direction and Stage

IDS/IPS inspect TCP flags, sequences, windows, and session structure to spot anomalies. If a sensor sees only one direction, it may struggle to tell whether a handshake completed. An inline IPS can block packets by rule, yet care is needed so legitimate traffic is not dropped during packet loss or asymmetric routing.

TLS encrypts HTTP payloads once established; sensors without authorized decryption rely primarily on TCP/TLS metadata and traffic patterns. **TCP state is a useful signal, but cannot replace application, IdP, or data-authorization logs.**

## 10. Tools for Observing Connection State

On Linux, `ss` reports kernel-recorded socket state; `conntrack` tools (if installed and permitted) expose the flow-tracking table. They answer **two different questions** and should be compared during investigations.

### 10.1. Observing TCP Sockets with `ss`

The commands below **only read state**:

~~~bash
# List TCP connections with numeric addresses/ports
ss -tan

# Socket state summary statistics
ss -s

# Sockets awaiting handshake completion on the receiving side
ss -tan state syn-recv

# Sockets waiting for local app close after peer sent FIN
ss -tan state close-wait

# TIME-WAIT sockets
ss -tan state time-wait

# Listening TCP sockets
ss -tln
~~~

**Illustrative** sample output; columns/state names may vary:

~~~text
State       Recv-Q Send-Q Local Address:Port      Peer Address:Port
LISTEN      0      128    10.20.30.50:443         0.0.0.0:*
ESTAB       0      0      10.20.30.50:443         10.10.10.25:51514
TIME-WAIT   0      0      10.20.30.50:443         10.10.10.26:51515
~~~

`Recv-Q` and `Send-Q` must be interpreted according to **socket type and state**. For LISTEN sockets, these relate to connection queues; do not interpret them identically to byte queues on an ESTABLISHED socket.

To see which process owns each socket, use `ss -tanp` with appropriate privileges. Insufficient permissions may leave process names blank even while connections exist.

### 10.2. Viewing Conntrack State

If the host uses Linux Netfilter conntrack and has the `conntrack` utility, read the table via:

~~~bash
# View tracked TCP entries; may require admin privileges
sudo conntrack -L -p tcp
~~~

This table can be large and contain sensitive traffic metadata; collect only in authorized environments, filtering and retaining per policy. Not all firewalls, cloud gateways, or reverse proxies use the same conntrack mechanism or expose this view.

Things to inspect include bidirectional addresses/ports, timeouts, reported protocol state, signs of return traffic seen, and entry counts. A missing conntrack entry while an endpoint socket still reports ESTABLISHED is completely possible.

### 10.3. Reading TCP Flags in Packet Captures

When authorized to capture on the proper interface, use Wireshark or `tcpdump` to view SYN/SYN+ACK/ACK, FIN, RST, and retransmissions. **Read-only** capture command scoped to a host pair:

~~~bash
sudo tcpdump -ni eth0 'tcp and host 10.10.10.25 and host 10.20.30.50'
~~~

Note the real interface may not be `eth0`; captures can contain sensitive data. Apply appropriate scope, capture duration, and access controls. For connections crossing load balancers/NAT/VPNs, document the **capture point** because 5-tuples, addresses, or payload visibility can change per segment.

### 10.4. Correlating Combined Signals When Monitoring

| Source | Key Data | Analysis Hint |
|---|---|---|
| Host sockets | SYN-RECV, ESTAB, CLOSE-WAIT, FIN-WAIT, TIME-WAIT, retransmissions | Endpoint stage and resource health |
| Firewall/NAT | Connection count, NEW rate, state table utilization, drops/timeouts | State pressure and policy enforcement |
| Load balancer | Active connections, backend resets, idle timeout, health | Mismatch between client and backend legs |
| IDS/IPS / packet capture | Flags, RTT, retransmissions, anomalous sequences | Actual packet sequence and suspicious behavior |
| Application / API | Accept/connect timeouts, TLS failures, HTTP status, request ID | Operational errors above TCP |
| Router / VPN | Links, routes, tunnel state, packet loss, MTU, ACL counters | Forwarding reachability and on-path policies |

## 11. Analyzing Common Scenarios

### Scenario A — Client Sends SYN, Sees No SYN + ACK

**Symptom:** client repeatedly retransmits SYN; app reports connect timeout.

**Hypotheses:** firewall blocks SYN; outbound/return path broken; packet reaches server yet server has no listening service; SYN + ACK blocked on return path; server or middlebox overloaded. If the host receives SYN on a closed port and is allowed to reply, it may emit RST instead of silence.

**How to isolate:** capture at client and near server, inspect bidirectional routes, firewall rules/counters, LISTEN state, and server load. If the server receives SYN without replying, investigation diverges from the case where the server sends SYN + ACK yet the client never receives it.

### Scenario B — Many SYN-RECV Entries on Server

**Symptom:** pending handshake requests climb, connection success rate drops.

**Hypotheses:** SYN flood, lost final ACKs due to network/policy error, insufficient server backlog or capacity, or sensor observing the wrong stage.

**How to isolate:** measure SYN/s, SYN+ACK/s, completed ACKs, source IP distribution, wait durations, CPU, backlog, and edge device health. Never rely on a single `ss` snapshot alone to declare malicious traffic.

### Scenario C — CLOSE-WAIT Climbing Steadily

**Symptom:** many sockets stuck in CLOSE-WAIT; process file descriptor count rises.

**Common explanation:** peer sent FIN, local TCP stack acknowledged it, yet the application still has not closed its own socket. A handler thread may be hung, missing a cleanup branch, or retaining a connection reference.

**Approach:** inspect owning process, logs, EOF handling, timeouts, and cleanup code paths. Changing routing or abruptly lowering TIME-WAIT duration will not fix the root cause of CLOSE-WAIT.

### Scenario D — Very High TIME-WAIT on Server

**Symptom:** high TIME-WAIT entries following a traffic spike.

**Interpretation:** the observed side may be actively completing many short-lived connections. Check open/close rates, keep-alive/connection pool design, resource limits, ephemeral ports, and timeouts. High TIME-WAIT **can be normal** if the system has sufficient capacity and shows no errors.

**Improvement:** reduce unnecessary churn, reuse connections where protocols allow, configure sensible app/proxy timeouts; avoid mechanically tweaking TCP parameters.

### Scenario E — TCP Reports ESTABLISHED Yet API Never Replies

**Symptom:** socket is ESTABLISHED, yet requests hang or time out.

**Hypotheses:** remote peer lost connection without local detection yet; packet loss/PMTU; proxy idle timeout; app blocked, deadlocked, or waiting on DB; TLS/HTTP error; authz rejected without clean client handling.

**How to isolate:** check retransmissions, socket wait durations, proxy/API logs, TLS signals, thread/connection pool state, and independent requests. **TCP ESTABLISHED is only one layer in the application serving chain.**

### Scenario F — Connections Fail Only Across Firewall or NAT

**Symptom:** direct calls within the same subnet work; cross-zone or VPN calls fail intermittently.

**Hypotheses:** full conntrack table, expired NAT entries, asymmetric routing, inconsistent inter-zone ACLs, or mismatched MTU.

**How to isolate:** compare 5-tuples and timestamps on both sides, inspect drops/conntrack events, bidirectional paths, HA failover state replication, NAT mappings, and TCP flags. Avoid blindly raising timeouts before finding where state is lost.

## 12. Protecting Connections in Network Architecture Design

These principles link TCP state knowledge directly to network security:

1. **Segment by function:** permit initiating TCP connections only between zones that truly need them; handle return traffic via policy and stateful tracking.
2. **Keep paths consistent:** for stateful firewalls/NAT, verify bidirectional routes, load balancing, failover, and state synchronization capabilities.
3. **Protect connection capacity:** size concurrent flows, connection rate, SYN backlog, conntrack/NAT tables, CPU, bandwidth, and timeouts for both normal load and anomalies.
4. **Reduce abuse potential:** apply rate limiting, SYN flood protection, anti-spoofing, ACLs, and DDoS defenses suited to network placement.
5. **Align timeouts across layers:** client, proxy, load balancer, firewall, VPN, and API must have consistent policies sufficient for business traffic; where they differ, apps need controlled close/retry handling.
6. **Place monitoring accurately:** sensors before/between/after TLS termination or NAT observe different fields; record exact event sources and data paths.
7. **Do not infer permissions from state:** a valid TCP connection still requires proper TLS, identity authentication, API authorization, and data limits.

### 12.1. Reference Policy Matrix

For an architecture with client network, gateway, API, and database:

| Connection Path | Policy Intent | Mechanisms to Coordinate |
|---|---|---|
| Client → gateway TCP/443 | Allow within public service scope | Rate limit, DDoS protection, TLS, WAF where appropriate |
| Gateway → API internal TCP port | Initiated only by gateway/trusted sources | Segmentation, service-to-service identity, request validation |
| API → database DB TCP port | Initiated only by approved workloads | Security group/ACL, DB identity, least privilege |
| Client → database DB TCP port | Deny directly | Segmentation, rules at data-network boundary |
| User network → firewall admin UI | Deny | Separate management plane, MFA/RBAC on admin network |

The goal is ensuring every device knows **which flows may initiate**, **which return flows belong to valid state**, and **which conditions must be denied**. Examples reflect logical policy only; exact syntax varies by product and architecture.

## 13. Self-Check Exercises

### Exercise 1 — Predict the State

A client calls `connect()` to a listening server. Fill in each side's state after these milestones:

1. Client has sent SYN, no reply received yet.
2. Server received SYN and sent SYN + ACK.
3. Client received SYN + ACK and sent final ACK.
4. Server received final ACK.

**Guiding answer:** (1) client SYN-SENT; (2) server SYN-RECEIVED; (3) client ESTABLISHED, server may still be SYN-RECEIVED while ACK is in flight; (4) server ESTABLISHED.

### Exercise 2 — Reading Connection Close

Client sends FIN; server sends ACK but has not yet sent FIN. What state is the client in once ACK arrives? What state is the server normally in?

**Guiding answer:** client **FIN-WAIT-2**; server **CLOSE-WAIT**. When the server closes its send direction and sends FIN, server enters LAST-ACK; client ACKs FIN and enters TIME-WAIT in the normal sequence.

### Exercise 3 — Security Incident Investigation

A firewall logs a sharp spike in **NEW connections**, followed by conntrack table exhaustion alerts. Simultaneously, the application cannot open new connections even though app CPU looks normal.

Name at least three data sources to inspect and two groups of short-term/long-term actions.

**Guiding answer:** compare edge connection rates, firewall entry counts and drops/timeouts, server TCP SYNs and handshake completion rates, router/flow logs, and DDoS telemetry. Short-term actions can include throttling anomalous traffic at the edge and protecting resources for valid flows; long-term actions require reviewing capacity, per-flow timeouts, segmentation, scaling, and application open/close behavior. Only raise table limits after understanding the root cause.

### Exercise 4 — Separating State Layers

A packet capture shows the TCP handshake completed, yet the browser receives HTTP 403. Can you conclude the firewall "blocked the TCP connection"?

**Guiding answer:** no. TCP was established at the observed points; HTTP 403 typically comes from the HTTP/application layer or a gateway/WAF generating the response. Identify which component returned 403 and inspect authentication, authorization, and API/gateway policies.

### Exercise 5 — Drawing Observation Points

For client → NAT → load balancer → API, draw how many TCP connections can exist, marking where addresses/ports change, where TLS terminates, and where connection state is stored. If the load balancer acts as a TCP proxy, distinguish **client ↔ LB** and **LB ↔ API**. Point out at least one scenario where the client remains ESTABLISHED while the backend connection has already been reset.

## 14. Key Terminology

| Term | Remember |
|---|---|
| **TCP connection state** | An endpoint's TCP state machine status during the connection lifecycle |
| **Three-way handshake** | SYN → SYN + ACK → ACK to establish TCP state |
| **SYN-SENT / SYN-RECEIVED** | Awaiting reply or handshake completion |
| **ESTABLISHED** | TCP connection established from the observer's side |
| **FIN / RST** | Orderly end of one direction / immediate connection reset or rejection |
| **CLOSE-WAIT** | Received FIN, waiting for local application to close |
| **TIME-WAIT** | Holding state briefly after completing normal teardown |
| **Half-close** | One send direction closed while the other can still transmit data |
| **Conntrack** | Middlebox mechanism tracking flow state for policy/NAT |
| **NEW / ESTABLISHED / RELATED / INVALID** | Connection tracking state labels, not endpoint TCP state machine states |
| **5-tuple** | Source IP, source port, destination IP, destination port, protocol |
| **Backlog** | Queue/structure bounding pending connection requests or ready connections per stack design |
| **SYN cookies** | Technique reducing state storage needed for pending SYNs when active |
| **Idle timeout** | Inactivity period before a component closes or evicts state |
| **State exhaustion** | Depleting resources used to store/process connection state |

## 15. Summary

**Connection state is the key to understanding when a TCP connection opens, transfers data, closes, or fails.** Clients and servers maintain their own TCP state; firewalls, NAT devices, VPN gateways, and load balancers also maintain their own flow-tracking state, often with different timeouts and enforcement rules. A connection operates reliably only when all these components hold compatible state and policies along both directions of the path.

When investigating incidents or designing network security architecture, always identify **where state is being observed**, **which SYN/ACK/FIN/RST packets actually traversed the path**, **whether middleboxes still hold valid entries**, and **which stage TLS/application/authorization reached**. Only then can you pick the right fix: repairing socket close logic, adjusting timeouts with evidence, scaling stateful firewalls, fixing asymmetric routing, or defending against SYN floods and DDoS.
