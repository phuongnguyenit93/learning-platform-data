# TCP Handshake: Connection Establishment and Security Essentials

When a browser opens a website running HTTPS over TCP, the client normally does not send the HTTP request immediately. First, the two endpoints must establish a **TCP connection** to agree on initial state and sequence numbers used for reliable data delivery. That procedure is called the **TCP three-way handshake**: **SYN → SYN-ACK → ACK**.

In the **TCP IP** chapter of module **SECURITY_NETWORK_SECURITY**, understanding the TCP handshake helps analyze traffic, diagnose firewall and routing issues, identify suspicious connections, design network segmentation, deploy IDS/IPS, and protect services from attacks such as **SYN floods**. The handshake only creates connection state at the transport layer; it **does not encrypt data, authenticate application identities, or grant access permissions**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP needs a three-way handshake and distinguish TCP from UDP.
2. Correctly read the **SYN** and **ACK** flags, as well as **Sequence Number** and **Acknowledgment Number** fields.
3. Describe the **LISTEN**, **SYN-SENT**, **SYN-RECEIVED**, and **ESTABLISHED** states on both sides.
4. Analyze a TCP packet capture using Wireshark or tcpdump and pinpoint where a connection stalls or breaks.
5. Explain how the handshake relates to **stateful firewalls**, NAT, load balancers, and IDS/IPS.
6. Identify risks of **SYN floods**, IP spoofing, connection hijacking, and layered defense principles.
7. Distinguish the **TCP handshake**, the **TLS handshake**, and QUIC connection establishment.

## 1. What Is the TCP Handshake and Why Is It Needed?

**TCP (Transmission Control Protocol)** is a connection-oriented transport-layer protocol. It provides a bidirectional ordered byte stream, acknowledgments, retransmission upon data loss, and flow/congestion control. TCP does not guarantee that a connection will always remain up or that data arrives within a fixed deadline; when network issues occur, applications still must handle timeouts and errors.

Before exchanging normal byte streams, both parties must establish enough state to:

- Confirm receipt of each other's required setup messages.
- Exchange **Initial Sequence Numbers (ISNs)**—the starting sequence numbers for the two independent transmission directions.
- Negotiate TCP options advertised in SYN packets such as MSS, Window Scale, SACK Permitted, and Timestamps (if supported).
- Create connection state to track bytes sent/received, receive windows, and retransmissions.

A TCP connection is normally identified by the 4-tuple **source IP, source port, destination IP, destination port** within the TCP protocol. When analyzing multiple traffic types, adding the protocol field (TCP/UDP) is commonly called a **5-tuple**.

Example:

| Component | Illustrative Value |
|---|---|
| Client | 10.20.10.15 |
| Ephemeral source port chosen by OS | TCP 51542 |
| Server | 10.20.20.25 |
| Destination service port | TCP 443 |
| Connection | 10.20.10.15:51542 → 10.20.20.25:443 |

The address and source port above are examples only. Servers typically **listen** on a configured port; clients typically use an **ephemeral port** assigned by the OS for the session.

### Why Three Steps Instead of Two?

Each side maintains an **independent sequence number space**. The client must announce its starting number; the server must both acknowledge the client's SYN and announce its own starting number; finally, the client must confirm it received the server's SYN. The third ACK signals the server to complete setup under the normal flow. These steps also help both sides handle delayed, duplicate, or lost packets on the network more robustly.

The handshake is not cryptographic proof of identity. An actor able to observe traffic or control the path can create situations where all three TCP packets appear while the application side is not yet properly protected.

## 2. The Three Steps of the TCP Handshake

Suppose the client picks ISN **1000**, the server picks ISN **7000**, and no data is sent in the SYN.

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.10.15:51542
    participant S as Server 10.20.20.25:443
    Note over C: CLOSED → SYN-SENT
    C->>S: 1. SYN, Seq=1000
    Note over S: LISTEN → SYN-RECEIVED
    S-->>C: 2. SYN + ACK, Seq=7000, Ack=1001
    Note over C: ESTABLISHED after sending ACK
    C->>S: 3. ACK, Seq=1001, Ack=7001
    Note over S: ESTABLISHED after receiving valid ACK
    C->>S: Application data when ready
    S-->>C: ACK / response data
~~~

| Step | Direction | TCP Flags | Sequence | Acknowledgment | Meaning |
|---|---|---|---:|---:|---|
| 1 | Client → Server | SYN | 1000 | No valid ACK | Client requests setup and announces its ISN |
| 2 | Server → Client | SYN, ACK | 7000 | 1001 | Server acknowledges client's SYN and announces server's ISN |
| 3 | Client → Server | ACK | 1001 | 7001 | Client acknowledges server's SYN; completes normal handshake |

**Rule to remember:** with a valid ACK, the **Acknowledgment Number** field represents **the sequence number of the next byte the receiver expects**. Because **SYN consumes one position in the sequence number space**, the ACK for a SYN equals **ISN + 1**, even though a typical SYN packet carries no application payload.

### Step 1 — SYN

The client invokes a connection open operation (e.g., an application's `connect` call). The OS sends a TCP segment with flag **SYN = 1**, announcing its ISN and desired TCP options. The client enters the **SYN-SENT** state.

At this point, there is no guarantee the server is listening or will accept the connection. A SYN packet only shows one side **attempted to initiate** a TCP session.

### Step 2 — SYN-ACK

If the SYN reaches a listening service and is processed by the TCP stack, the server typically replies with a segment having **SYN = 1, ACK = 1**. The server announces its own ISN and sets Ack = client ISN + 1. The server side enters **SYN-RECEIVED** in the standard handshake model.

If no process is listening on the port and the packet is handled normally, the destination host may return **RST** to reject the connection. If a firewall silently drops the SYN, the client may receive no response at all.

### Step 3 — ACK

The client receives and validates the SYN-ACK, then sends an ACK with Ack = server ISN + 1. The client can consider the connection established upon processing SYN-ACK and sending ACK; the server transitions to **ESTABLISHED** upon receiving the valid ACK. Afterward, both sides can exchange application byte streams over TCP.

A pure ACK packet carrying no data **does not consume a sequence number**. Thus in the example, the client's Sequence remains 1001 in step 3. The step 3 packet can sometimes carry data, though data is not required to finish the handshake.

### Formula View

Let **x** be the client's ISN and **y** be the server's ISN:

~~~text
Client → Server: SYN      Seq = x
Server → Client: SYN,ACK  Seq = y      Ack = x + 1
Client → Server: ACK      Seq = x + 1  Ack = y + 1
~~~

Sequence numbers are 32-bit values interpreted modulo 2³² as needed. These rules apply to the standard TCP handshake **without data in SYN**; extensions such as TCP Fast Open may allow payload in the SYN packet, in which case ACK calculation must account for payload bytes as well.

## 3. Reading Flags and Fields in the TCP Header

The TCP header contains these key fields:

| Field / Flag | Meaning in Handshake | Analysis Notes |
|---|---|---|
| Source Port / Destination Port | Client source port and server service port | Port 443 commonly carries HTTPS/TCP, yet port number alone does not prove TLS is running |
| Sequence Number | Sequence number for the sending direction; SYN announces initial number | Do not confuse Sequence with **packet** count; TCP numbers **bytes** |
| Acknowledgment Number | Next byte the peer needs to send, when the ACK flag is set | Must check the ACK flag; the ACK field value in the initial SYN has no acknowledgment meaning |
| SYN | Requests sequence number synchronization when starting a connection | A retransmitted SYN may carry the same ISN |
| ACK | Indicates the Acknowledgment Number field is valid | Normal TCP data segments also typically carry ACK |
| RST | Resets/rejects a connection or signals no matching state | Must determine who emitted RST and check firewall/middlebox rules |
| FIN | Sender has finished transmitting its byte stream in that direction | **FIN belongs to connection teardown**, not connection establishment |
| Window | Advertised receive window for flow control | Distinct from the congestion window managed internally by the sender |
| Options | Options supporting TCP performance/features | Many options must be negotiated in SYN |
| Checksum | Error check over the TCP segment and IP pseudo-header | Checksum provides no authentication against intentional tampering |

Wireshark and tcpdump commonly display:

~~~text
[S]   = SYN
[S.]  = SYN + ACK
[.]   = ACK
[R]   = RST
[R.]  = RST + ACK
[F.]  = FIN + ACK
[P.]  = PSH + ACK
~~~

The dot in tcpdump notation denotes the **ACK** flag; it does not mean closing the connection. The **PSH** flag often appears during data transfer, yet does not by itself define application message boundaries.

### TCP Options in SYN

| Option | Role | Pitfalls to Avoid |
|---|---|---|
| **MSS (Maximum Segment Size)** | Announces the max TCP payload size the option sender wants to receive in one segment | MSS is not MTU; MSS primarily applies to data sent **to** the announcer |
| **Window Scale** | Allows representing receive windows larger than the original 16-bit Window field | Scale factor must be negotiated during setup, not added arbitrarily mid-session |
| **SACK Permitted** | Signals ability to use Selective Acknowledgment to describe received byte ranges | SACK aids loss recovery; it does not authenticate data |
| **Timestamp** | Aids RTT measurement and protection against wrapped/old segments in some implementations | Not a system clock usable for identity verification |
| **ECN-related signaling** | Can support congestion signaling per ECN when both endpoints and path support it | Not an anti-attack or encryption mechanism |

MSS, receive windows, and RTT affect performance, while TLS/mTLS, application authentication, and network policy address separate security goals. You cannot infer a session is "secure" merely because all TCP options are present.

## 4. TCP States and What Happens on Packet Loss?

A common connection-opening model:

~~~mermaid
flowchart TD
    CL["Client: CLOSED"] -->|"Send SYN"| CS["SYN-SENT"]
    SL["Server: LISTEN"] -->|"Receive SYN, send SYN-ACK"| SR["SYN-RECEIVED"]
    CS -->|"Receive SYN-ACK, send ACK"| CE["Client: ESTABLISHED"]
    SR -->|"Receive valid ACK"| SE["Server: ESTABLISHED"]
    CS -.->|"Timeout / error / RST"| CF["Connection failure"]
    SR -.->|"No ACK received, timeout exceeded"| SF["Drop pending state"]
~~~

Special branches exist such as simultaneous open (both sides send SYN), though that is not the typical path of a client connecting to a listening server.

### Case A: Initial SYN Is Lost

The client receives no reply and may **retransmit the SYN** per the OS timeout strategy. If no reply ever arrives, connect may fail with a timeout. Lack of SYN-ACK does not prove the server is down: DNS could have returned a wrong IP, or there may be a one-way path, NAT, ACL, firewall, or server issue.

### Case B: SYN-ACK Is Lost

The server may remain in **SYN-RECEIVED**, waiting for ACK and retransmitting SYN-ACK per OS mechanics. The client has received no reply and may also retransmit SYN. In a packet capture, repeated SYN or SYN-ACK packets **do not automatically prove an attack**.

### Case C: Third ACK Is Lost

The client may consider the connection established while the server is still waiting for ACK; the server may retransmit SYN-ACK. A valid ACK or subsequent client data packet may allow the server to finish state transition, depending on implementation and scenario. Thus, **observe both ends** when investigating inconsistent connection state.

### Case D: RST or ICMP

If a server receives SYN on a port with no listening service, a TCP **RST** reply is common. A filtering device can also actively reject via RST or an appropriate ICMP message, or silently **drop** the packet causing the client to time out. Identify the source, timing, and policy before attributing root cause.

### Handshake Success Does Not Mean the Application Works

Once TCP is ESTABLISHED, the application can still fail due to TLS handshake failure, bad certificate, proxy unable to reach backend, missing permissions, HTTP 5xx from the server, or database unavailability. Checking TCP verifies only one part of the path.

## 5. Analyzing a Simple Packet Capture

Suppose Wireshark/tcpdump records these three segments. Private addresses and Sequence values are illustrative only; capture tools may display **relative** rather than absolute sequence numbers:

~~~text
09:00:00.000000 IP 10.20.10.15.51542 > 10.20.20.25.443: Flags [S],  seq 1000, win 64240, length 0
09:00:00.012000 IP 10.20.20.25.443 > 10.20.10.15.51542: Flags [S.], seq 7000, ack 1001, win 64240, length 0
09:00:00.013000 IP 10.20.10.15.51542 > 10.20.20.25.443: Flags [.],  seq 1001, ack 7001, win 502, length 0
~~~

**Proper reading steps:**

1. **Match the same connection** by source/destination IP and port, examining both outbound and inbound directions.
2. Find the **SYN without ACK** to determine who initiated the connection.
3. Check for a **SYN-ACK in the return direction** and whether ACK equals client ISN + 1.
4. Check for the **third ACK** acknowledging server ISN + 1.
5. Inspect subsequent data/TLS packets to see if the application began exchanging data.
6. Correlate firewall, load balancer, proxy, and OS logs along with synchronized timestamps across observation points.

The time delta between SYN and SYN-ACK is a useful indicator of path and response processing time; **do not** assume it equals pure network RTT, because processing time, capture location, and implementation factors also contribute.

### Controlled Packet Capture Example on Linux

Run only on hosts or networks you are authorized to administer, strictly within testing scope:

~~~bash
# View current interface names and addresses
ip -br address

# Check TCP sockets by state
ss -nt state syn-sent
ss -nt state syn-recv
ss -nt state established

# Observe up to 30 segments for TCP 443 to an authorized host
sudo tcpdump -i eth0 -nn -c 30 'host 10.20.20.25 and tcp port 443'

# If filtering only for SYN flags: includes both SYN and SYN-ACK
sudo tcpdump -i eth0 -nn -c 30 'host 10.20.20.25 and tcp[tcpflags] & tcp-syn != 0'
~~~

**eth0** is only a hypothetical interface name; in real environments, substitute the appropriate name. Filtering strictly for SYN **will not** show the third ACK if that ACK lacks the SYN flag. Therefore, to verify all three steps, use a general TCP/host/port filter and inspect each packet.

Windows PowerShell example:

~~~powershell
# Test TCP connectivity from the current host to an authorized target
Test-NetConnection -ComputerName 10.20.20.25 -Port 443
~~~

That command reports whether TCP connection succeeds, yet **does not replace packet capture** and does not prove TLS certificates, application authorization, or HTTP payloads work properly.

In Wireshark, you can use display filters:

~~~text
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
ip.addr == 10.20.20.25 && tcp.port == 443
tcp.analysis.retransmission
~~~

Display filters only show already captured packets; if the initial capture filter dropped ACKs or captured only one direction, you cannot conclude the peer did not send them. For protocols using IPv6, adjust IP filters accordingly. Packet captures may contain internal IPs, metadata, or sensitive data; control scope, access, and retention.

## 6. TCP Handshake Across Firewalls, NAT, and Load Balancers

### 6.1. Stateful Firewalls Track Flows

A **stateful firewall** typically uses connection state to permit return traffic matching designed policies. A SYN packet can create a tracking entry; subsequent SYN-ACK/ACK and data packets must match policy and valid state. Creating tracking state before the handshake completes **does not** mean the client is authenticated by the application.

For example, when allowing clients in an application zone to reach TCP 443 on an internal service: the firewall can permit SYN per source–destination rules and allow return traffic belonging to that tracked connection. There is no need to open a broad rule permitting all traffic from the server back to the entire client network.

### 6.2. NAT Rewrites Addresses and/or Ports

With NAT/PAT, addresses and ports observed **before** and **after** the translation device can differ. When stitching handshake logs across multiple points, you need NAT translation logs, timestamps, and connection tracking info. Never compare two 5-tuples on opposite sides of NAT and conclude they belong to different connections.

### 6.3. Load Balancers Can Terminate Connections

A load balancer in TCP proxy mode may establish **two separate TCP connections**: one from client to load balancer, and one from load balancer to backend. Thus, a successful client-side handshake while the backend still fails is entirely possible. In pass-through or other modes, packet paths and handshake endpoints differ; inspect the exact architecture.

### 6.4. Asymmetric Routing

If SYN traverses Firewall A while SYN-ACK returns along a path lacking matching state, the security device may drop the packet. Investigate this by comparing bidirectional routing, NAT, connection tracking, and logs at each point. Some deployments support state synchronization or symmetric path design; never "quick-fix" it by opening all inter-zone traffic.

### 6.5. Segmentation and Least Privilege

Internet, DMZ, application, database, and management zones should have an **allowed connection matrix**. For example, a public gateway may accept HTTPS from the Internet, while management SSH ports need not be exposed on public paths. A successful handshake to a database from a non-business source is a signal to audit policy, even though it does not by itself prove unauthorized database login.

## 7. Security Risks Tied to the Handshake

### 7.1. SYN Flood: Exhausting Connection Handling Resources

A **SYN flood** attempts to generate massive numbers of connection-open requests. If a server or middlebox maintains large amounts of **SYN-RECEIVED** state or must process excessive traffic, resources for legitimate connections can suffer. Attacks can use spoofed source addresses, distributed real sources, or varied tactics; not every SYN flood manifests only as a huge half-open table.

~~~mermaid
sequenceDiagram
    participant A as Many sources / anomalous traffic
    participant F as Edge device
    participant S as Server
    A->>F: Massive TCP SYNs
    F->>S: SYNs permitted by policy
    S-->>F: SYN-ACK / allocate resources
    Note over S: State and processing pressure may arise
    Note over F,S: Filtering, rate limits, SYN cookies / SYN proxy per architecture
~~~

Defense layers to consider:

- **Reduce public surface:** expose only strictly required service ports; restrict management networks and internal ports.
- **SYN cookies** when OS-supported and appropriate: reduces the need to store state for pending requests; behavior and trade-offs depend on OS, version, and TCP options.
- **SYN proxy / TCP proxy** or DDoS mitigation appliances: verify/throttle connections before forwarding to backends per product capabilities.
- **Controlled rate and resource limits:** tune backlog, timeouts, and serving capacity from measurements without blocking legitimate users.
- **Source spoofing filtering and upstream coordination:** enforce anti-spoofing where feasible; use upstream scrubbing if traffic already saturates the link.
- **Monitoring and response:** track SYN rate, handshake completion ratio, retransmissions, pending connections, service latency, and drop rates.

Do not treat "increasing backlog" as a complete solution: if inbound bandwidth is saturated or edge/application resources are bottlenecked, mitigation must occur elsewhere on the path.

### 7.2. IP Spoofing and Sequence Number Prediction

A SYN packet can carry a **spoofed source IP** if infrastructure permits it. However, in a normal TCP connection, to complete the three-way handshake off-path, the spoofer also needs a valid ACK for the server's ISN, which is normally unseen when replies go to the impersonated IP.

Choosing **unpredictable ISNs** and deploying appropriate TCP protections reduce off-path spoofing or injection risks. Still, an actor who can observe or control the path poses different threats. **The TCP handshake does not prove the sender owns an account or is authorized to use an application.**

### 7.3. Spoofed RST, Session Hijacking, and Data Injection

With sufficient knowledge and network position, sending forged RST packets or segments can disrupt or manipulate a TCP session. Sequence number and state checks make these attacks harder in many cases, yet do not replace content encryption and authentication.

For sensitive data, deploy proper **TLS**, verify server certificates, manage keys, and enforce application-layer authentication/authorization. An IDS/IPS or firewall can help detect certain anomalies, though it should not be the sole assurance mechanism.

### 7.4. State Exhaustion on Firewalls and Middleboxes

Not only servers—firewalls, NAT gateways, and load balancers also maintain connection tracking state. When abnormal handshake volume spikes, their state tables or CPU may be stressed. Monitor session counts, pending states, drop reasons, recovery behavior, and resource-exhaustion policies.

## 8. Separating TCP Handshake from TLS, HTTP, and QUIC

In web systems, the word "handshake" can refer to different things:

| Stage / Mechanism | Main Purpose | Does It Replace the TCP Handshake? |
|---|---|---|
| **DNS lookup** | Find service IP addresses by name | No. DNS typically occurs before connecting, though caches or alternate resolution may be used |
| **TCP three-way handshake** | Create TCP connection, synchronize sequence numbers and options | This is the TCP handshake itself |
| **TLS handshake** | Negotiate cryptographic parameters, authenticate server, establish keys, optionally authenticate client | No. For TLS over TCP, TCP setup normally occurs first |
| **HTTP request/response** | Exchange business messages once required transport and security layers are ready | No. HTTP defines request/response semantics |
| **QUIC / HTTP/3** | QUIC runs over **UDP**, integrating TLS 1.3 security and its own transport mechanisms | Does not use the TCP three-way handshake for QUIC connections |

Example with HTTPS using HTTP/1.1 or HTTP/2 over TCP:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web server
    B->>W: TCP SYN
    W-->>B: TCP SYN-ACK
    B->>W: TCP ACK
    B->>W: TLS ClientHello
    W-->>B: Server TLS messages
    B->>W: Remaining TLS steps per version/config
    Note over B,W: TLS channel established
    B->>W: HTTP request over TLS
    W-->>B: HTTP response over TLS
~~~

Detailed TLS ordering depends on version, session resumption, and enabled features; the diagram only illustrates protocol boundaries. If the TCP handshake succeeds yet TLS certificate validation fails, the browser should still reject the HTTPS connection.

**HTTP/3 uses QUIC over UDP** (commonly UDP port 443); when investigating a modern web service, seeing no TCP SYN on port 443 **does not automatically** mean there is no HTTPS traffic. Account for both TCP and UDP according to the deployed technology.

## 9. Diagnosing Incidents from Common Packet Patterns

| Observed Pattern | Possibilities to Check | Next Verification Step |
|---|---|---|
| Multiple SYNs from client, no reply | Routing failure, ACL/firewall drop, wrong IP/port, unreachable server or lost replies | Capture on server/edge side, check routes, NAT, deny logs |
| SYN → fast RST | No listening service, rejecting device, or reject policy | Pinpoint exact RST sender, check service sockets |
| SYN and SYN-ACK seen, missing final ACK | Return/outbound packet loss, asymmetric firewall, one-sided capture | Compare captures on both ends and firewall state |
| SYN-ACK retransmitted repeatedly | Server hasn't received valid ACK, packet loss, or state inconsistency | Compare sequence numbers, timestamps, NAT, and middleboxes |
| Full SYN/SYN-ACK/ACK yet no app data returned | TLS failure, app auth failure, proxy/backend error, overloaded server, or upper-layer timeout | Check TLS alerts, HTTP, access/error logs, and backend |
| Sharp spike in SYNs, very few completed handshakes | SYN flood, widespread connection outage, mass client retries | Compare baseline, source/dest diversity, handshake ratio, resources |
| Complete handshake captured at client yet server lacks connection | Captured across load balancer/proxy, lost backend state, wrong time or path | Determine whether one or multiple TCP sessions exist; compare exact 5-tuples per hop |
| TCP 443 shows no SYN yet HTTPS traffic exists | Persistent/reused TCP connection or HTTP/3 running over UDP | Inspect full time window, existing TCP sockets, and UDP/QUIC |

A packet pattern is only a **signal**, not a final verdict. For instance, repeated SYNs can come from packet loss, client retries, or attack traffic. Cross-check **target asset, business purpose, recent changes, baseline, source count, timing, and logs at control points**.

### Short Investigation Workflow

1. **Identify the connection:** hostname/IP, port, true source, NAT, TCP or UDP.
2. **Check listening service:** bound to right IP and port, process running.
3. **Observe bidirectional path:** are SYN, SYN-ACK, ACK present? Any RST, retransmissions, or ICMP?
4. **Cross-check firewall/NAT/load balancer:** allow/deny rules, session state, translation tables, routing direction, resource health.
5. **Separate transport vs. higher layers:** if TCP is ESTABLISHED, move to TLS/HTTP/application logs.
6. **Verify remediation:** test both permitted connections and connections that must be blocked; monitor to avoid overly broad rules.

## 10. Real-World Scenario: API Connecting to Database Through a Firewall

Suppose a system has three network zones:

- **Frontend:** 10.20.10.0/24, serving user requests.
- **Backend:** 10.20.20.0/24, hosting APIs permitted to reach the database.
- **Database:** 10.20.30.0/24, running PostgreSQL on TCP 5432.

Under least privilege, only required backend workloads may initiate new connections to the database. Frontend has no reason to connect directly to the database port.

| Source → Destination | SYN | Intended Policy Outcome |
|---|---|---|
| API 10.20.20.15 → DB 10.20.30.25:5432 | Crosses control point | Allowed if matching approved workload and rule |
| Frontend 10.20.10.16 → DB 10.20.30.25:5432 | Crosses control point | Rejected or dropped per config |
| Internet → DB 10.20.30.25:5432 | No valid public path | Directly unreachable |
| Admin → DB via approved admin channel | Via dedicated source/dest and auth | Granted strictly on need with logging |

**Common trap:** Seeing a SYN-ACK in an API-side capture does not prove the API authenticated into PostgreSQL. SYN-ACK only proves the TCP service replied to the connection-open request. You must also check database authentication, TLS if used, account privileges, and application rules.

When the database suddenly becomes unreachable, a logical diagnostic tree is:

~~~text
Did the API send SYN?
   |
   +-- No  --> Check app, DNS, sockets, routing on the API host.
   |
   +-- Yes --> Did SYN reach the database / firewall?
                 |
                 +-- No  --> Check routing, ACLs, NAT, segmentation.
                 |
                 +-- Yes --> Did the database return SYN-ACK or RST?
                               |
                               +-- No  --> Check listening port,
                               |           DB-side firewall, resources.
                               |
                               +-- SYN-ACK --> Did final ACK reach DB?
                                                |
                                                +-- No  --> Check return path,
                                                |           firewall state, NAT.
                                                |
                                                +-- Yes --> Move to TLS/DB
                                                            auth and app logs.
~~~

When multiple paths exist, verify each signal at the relevant observation point. Never assume a packet reached the server merely because it was observed leaving the client.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "SYN-ACK means both sides finished the handshake." | The server side normally still awaits the valid third ACK. |
| "ACK equals the packet number just received plus one." | ACK is the **next byte expected**, not packet count; SYN/FIN consume one sequence position. |
| "Once TCP is open, data is encrypted." | TCP provides no encryption; TLS or another appropriate mechanism is needed. |
| "TCP handshake authenticates the user." | The handshake establishes transport state and does not replace application identity checks and authorization. |
| "Seeing no SYN proves the website is down." | Could be a reused persistent connection, incomplete capture, or HTTP/3 running over QUIC/UDP. |
| "Every repeated SYN is an attack." | Retransmission can stem from packet loss or network faults; examine rate, source pattern, and state. |
| "TCP port 443 is always valid HTTPS." | Port only routes to a service; it does not prove TLS or a valid certificate. |
| "Firewalls only need to open outbound ports." | Stateful inspection, return paths, NAT, asymmetric routing, and inter-zone policies all matter. |
| "SYN cookies stop every kind of DDoS." | They reduce some state-holding pressure, yet do not fix bandwidth saturation, app overload, or other attacks. |

## 12. Review Questions and Exercises

**Question 1.** Client has ISN = 42000 and server has ISN = 81000. Without payload in SYN, what are the Sequence/Acknowledgment numbers across the three steps?

**Answer:** Client SYN Seq = 42000; Server SYN-ACK Seq = 81000, Ack = 42001; Client ACK Seq = 42001, Ack = 81001.

**Question 2.** A client capture shows SYN, SYN-ACK, ACK, followed by a TLS alert. Did the TCP handshake fail?

**Answer:** The normal TCP handshake completed according to the client capture. The observed failure occurred at the TLS stage or higher context; inspect the alert, certificate, protocol, and server logs.

**Question 3.** Why might a stateful filtering device block SYN-ACK even though the client sent SYN?

**Hint:** SYN may have taken another path, state entry was never created or expired, policy mismatch, NAT error, device overload, or asymmetric return routing.

**Question 4.** A server receives many SYNs but very few third ACKs. Can we conclude it is under attack?

**Answer:** Not yet. Check baseline traffic, source IPs, spike magnitude, latency, packet loss, routing, and server/firewall resources. SYN flood is one possibility, though network outages or mass retries can produce similar signals.

**Controlled Lab Exercise:** On a test client and server you administer, have the server listen on a TCP port, connect normally from the client, and capture packets on both sides. Perform the following:

1. Identify SYN, SYN-ACK, ACK and verify Sequence/Acknowledgment values.
2. Record the ephemeral source port, destination port, MSS, and Window Scale if present.
3. Verify the client connects to a port with a running service, then observe the response when targeting a port **with no listening service** in the test environment.
4. Compare observations from both sides and firewall logs; clearly distinguish RST, timeout, and an established connection.
5. If the application uses TLS, pinpoint where the TCP handshake ends and TLS begins.

Do not run flood or overload tests against production systems; the exercise objective is understanding the protocol and accurately analyzing authorized traffic captures.

## Key Takeaways

**TCP three-way handshake = SYN → SYN-ACK → ACK.** Client and server exchange two independent ISNs and acknowledge each other's sequence numbers; SYN consumes one sequence number, so the ACK for a normal SYN equals **ISN + 1**. The server completes the normal handshake only upon receiving the final valid ACK.

When auditing network security, cross-check the handshake against **permitted flows, trust boundaries, stateful firewalls, NAT, IDS/IPS, and bidirectional visibility**. The handshake tells you how a TCP connection is established; identity, encryption, application authorization, and availability require additional defense layers.
