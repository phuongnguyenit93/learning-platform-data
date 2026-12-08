# ICMP, TTL, Hop Limit, and How Ping and Traceroute Work

When an IP packet traverses a network, a router may need to inform the sender of a problem: the destination is unreachable, the packet's lifetime has expired, or a header parameter is invalid. **ICMP (Internet Control Message Protocol)** provides such control and error-reporting messages. Two familiar tools are **ping**, which uses ICMP Echo to test reachability and responsiveness of a host, and **traceroute**, which sends probe packets with incrementally increasing TTL or Hop Limit values to discover routers along the path.

In IPv4, the **TTL (Time To Live)** field limits how many times a packet is forwarded through routers. In IPv6, the corresponding field is **Hop Limit**. Each router decrements this value when forwarding; if it reaches zero, the router drops the packet and typically sends ICMP Time Exceeded back to the source. Traceroute leverages these replies to identify each hop.

This lesson belongs to the **Ethernet and IP** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects IP addressing, routing, ICMPv4/ICMPv6, TTL, Hop Limit, and network diagnostics to explain why ping and traceroute work as well as the limitations of the results they report.

After this lesson, you will be able to:

- Explain the role of ICMP in IPv4 and ICMPv6 in IPv6.
- Recognize ICMP Echo, Time Exceeded, and Destination Unreachable messages.
- Describe how routers decrement TTL or Hop Limit when forwarding packets.
- Distinguish IP TTL from DNS TTL and application timeouts.
- Explain how ping measures RTT and packet loss.
- Describe how traceroute increases TTL/Hop Limit to discover hops.
- Distinguish traceroute using UDP, ICMP Echo, and TCP probes.
- Interpret `*` markers and explain why a hop may not reply.
- Use ping, traceroute/tracert, and related tools to diagnose networks.
- Interpret results in the presence of firewalls, rate limiting, NAT, and asymmetric routing.

## 1. What Role Does ICMP Serve?

**ICMP** is an Internet-layer control protocol accompanying IP so hosts and routers can exchange status information and error reports. ICMP does not transport application data like TCP or UDP; it supports IP operation and diagnostics.

Common ICMP scenarios:

- A router cannot forward a packet to the target network or host.
- A packet's TTL/Hop Limit expires during forwarding.
- A packet cannot be processed due to an invalid header parameter.
- A host sends an Echo Request and receives an Echo Reply to verify responsiveness.
- A network device reports a packet-size limit.

ICMP is encapsulated inside IP. For IPv4, the IP Protocol field has value 1 for ICMP. For IPv6, ICMPv6 has Next Header 58. ICMPv6 also participates in essential functions such as Neighbor Discovery and Path MTU Discovery.

### 1.1. ICMP does not guarantee delivery

ICMP does not establish sessions like TCP and does not guarantee every message arrives. An ICMP message can be lost, filtered by a firewall, or rate-limited by a router.

Consequently, receiving no ICMP reply is not sufficient to conclude a host or link is down. You must correlate with actual TCP/UDP connections, application logs, and observations from other hops.

### 1.2. Message structure

An ICMP message typically contains:

- **Type:** message category, such as Echo Request or Time Exceeded.
- **Code:** finer detail within a message type.
- **Checksum:** verifies integrity of the ICMP message.
- **Rest of Header / fields:** fields dependent on the message type.
- **Data:** additional payload or a quoted portion of the triggering packet in error messages.

IPv4 error messages normally include the header and part of the payload of the offending packet so the sender can identify which packet or flow encountered the issue. ICMPv6 also includes a portion of the original packet in error messages per protocol rules.

## 2. Key ICMP Message Types

ICMPv4 and ICMPv6 have separate Type/Code spaces. Do not apply Type numbers from one version to the other.

### 2.1. Echo Request and Echo Reply

Ping uses the Echo message pair:

| Version | Echo Request | Echo Reply |
| --- | --- | --- |
| ICMPv4 | Type 8, Code 0 | Type 0, Code 0 |
| ICMPv6 | Type 128, Code 0 | Type 129, Code 0 |

The sender transmits an Echo Request carrying an identifier, sequence number, and payload. The receiver can return an Echo Reply with matching metadata so the sender correlates replies with probes sent.

### 2.2. Time Exceeded

Routers send Time Exceeded when TTL or Hop Limit expires during forwarding:

| Version | Type | Common codes |
| --- | ---: | --- |
| ICMPv4 | 11 | 0: TTL expired in transit; 1: fragment reassembly time exceeded |
| ICMPv6 | 3 | 0: Hop Limit exceeded in transit; 1: fragment reassembly time exceeded |

Traceroute relies primarily on the Type/Code response indicating hop limit exceeded in transit.

### 2.3. Destination Unreachable

Destination Unreachable reports that a packet could not be delivered to the destination or target service for a specific reason.

Examples:

- ICMPv4 Type 3 has codes for network unreachable, host unreachable, protocol unreachable, port unreachable, and fragmentation needed.
- ICMPv6 Type 1 has codes such as no route, administratively prohibited, address unreachable, and port unreachable.

In classic UDP traceroute targeting an unused high port on the destination, the destination host typically replies with ICMPv4 Destination Unreachable, Code 3 (Port Unreachable). This signals that the probe reached the destination host and traceroute finishes.

### 2.4. Other notable messages

- ICMPv4 Parameter Problem (Type 12) reports an error in the IPv4 header.
- ICMPv4 Redirect (Type 5) was used to advertise better routes in some environments; usage depends on security policy and configuration.
- ICMPv6 Packet Too Big (Type 2) reports that a packet exceeds a link's MTU along the path, critical for IPv6 Path MTU Discovery.
- ICMPv6 Parameter Problem (Type 4) reports errors processing IPv6 headers or options.

ICMPv6 also includes Neighbor Solicitation, Neighbor Advertisement, and Router Solicitation/Advertisement as part of Neighbor Discovery. These are not ping messages and serve distinct roles in IPv6 operation.

## 3. TTL in IPv4 and Hop Limit in IPv6

### 3.1. IPv4 TTL

The IPv4 header has an 8-bit TTL field. The original concept was to limit packet lifetime in seconds, but in modern networking, routers decrement TTL by at least one at each forwarding step. The practical value is therefore treated as a hop limit.

When a router receives a packet to forward:

1. The router processes the header and decrements TTL.
2. If TTL becomes 0 after decrementing, the router drops the packet.
3. The router typically sends ICMP Time Exceeded back to the source address, if policy and conditions permit.
4. If TTL remains greater than 0, the router forwards the packet per its routing table.

TTL prevents packets from looping forever when routing loops exist. Without this limit, packets could circulate endlessly and exhaust network resources.

### 3.2. IPv6 Hop Limit

IPv6 uses an 8-bit **Hop Limit** field instead of TTL. Each router decrements Hop Limit by one when forwarding. If it hits zero, the router drops the packet and may send ICMPv6 Time Exceeded, Type 3 Code 0.

The name Hop Limit accurately reflects modern usage: limiting router forwarding hops. IPv6 has no separate TTL field in its base header.

### 3.3. Example across routers

Suppose a sender transmits an IPv4 packet with initial TTL 3:

```text
Sender -- TTL 3 --> Router A
Router A decrements to 2, then forwards
       -- TTL 2 --> Router B
Router B decrements to 1, then forwards
       -- TTL 1 --> Router C
Router C decrements to 0, drops packet
Router C -- ICMP Time Exceeded --> Sender
```

With this counting rule, a packet with TTL 1 expires at the very first router it hits when that router attempts to forward it. Traceroute sends multiple probes with increasing TTL/Hop Limit values to elicit replies from progressively farther routers.

### 3.4. TTL is not a precise clock

Although TTL in the IPv4 header originated from a lifetime concept, modern routers typically decrement by at least one per hop. Do not interpret remaining TTL as seconds left to live or use it to compute transit duration.

IP TTL is also distinct from DNS TTL, which specifies how long a record may be cached, and from socket or application timeouts.

## 4. How Does Ping Work?

**Ping** sends Echo Requests to a destination address and waits for Echo Replies. When a reply arrives, the tool computes the round-trip time (RTT) from the send and receive timestamps.

### 4.1. Basic sequence

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Router / Network
    participant H as Destination Host
    S->>R: ICMP Echo Request
    R->>H: Forward IP packet
    H-->>R: ICMP Echo Reply
    R-->>S: Forward back to source
    Note over S: Compute RTT from send time to reply arrival
```

Ping does not establish a TCP connection. It tests sending and receiving Echo over IP, but it does not prove a specific TCP port or application service is running.

### 4.2. Identifier, sequence, and payload

Ping typically puts an identifier and sequence number into the Echo Request. Sequence numbers identify individual probes; the payload may include sample bytes and a timestamp depending on the tool.

The receiver returns an Echo Reply so the sender can match it. If no reply arrives before timeout, ping records that probe as unanswered within that window.

### 4.3. What does RTT measure?

Ping's RTT covers the total time from sender to destination and back to sender, which can include:

- Transmission and propagation time across links.
- Processing and queueing delays at routers.
- ICMP handling time on the destination host.
- The return path, which may differ from the outbound path.
- Scheduling and latency at both endpoints.

RTT is not one-way latency. Measuring one-way delay requires sufficiently accurate clock synchronization between endpoints and specialized measurement methods.

### 4.4. Packet loss and statistics

Ping typically reports packets sent, received, lost, and RTT statistics such as minimum, average, maximum, or variation. Ping packet loss is the fraction of Echo Requests that did not receive an Echo Reply within the measurement window.

Losing Echo Replies does not necessarily mean application TCP/UDP data is also being lost. Routers or firewalls may deprioritize or rate-limit ICMP while forwarding application traffic normally.

## 5. Running Ping and Reading Output

### 5.1. Linux examples

```bash
# Send 4 Echo Requests to a sample IPv4 address
ping -4 -c 4 192.0.2.10

# Send 4 Echo Requests to a sample IPv6 address
ping -6 -c 4 2001:db8::10

# Specify interval between probes
ping -i 0.5 -c 10 192.0.2.10
```

Addresses `192.0.2.0/24` and `2001:db8::/32` are reserved for documentation, examples, and testing; they are not public Internet host addresses.

### 5.2. Windows examples

```powershell
# Send 4 IPv4 Echo Requests
ping -4 -n 4 192.0.2.10

# Send IPv6 Echo Requests
ping -6 -n 4 2001:db8::10
```

Ping options differ across operating systems. Check the local tool's help before using advanced flags.

### 5.3. Sample output

```text
Reply from 192.0.2.10: bytes=32 time=12ms TTL=58
Reply from 192.0.2.10: bytes=32 time=11ms TTL=58
Reply from 192.0.2.10: bytes=32 time=13ms TTL=58
Reply from 192.0.2.10: bytes=32 time=12ms TTL=58

Packets: Sent = 4, Received = 4, Lost = 0 (0% loss)
Approximate round trip times:
  Minimum = 11ms, Maximum = 13ms, Average = 12ms
```

This is simulated output for illustration:

- `time` is the measured RTT for each Echo Reply.
- 0% loss means all four probes received a reply within the timeout.
- `TTL=58` is the remaining TTL in the Echo Reply when it arrived at the sender, not the RTT, and it does not by itself tell you the exact initial TTL set by the destination host.

### 5.4. Why might ping fail?

- The destination host is down or lacks a valid route.
- A firewall blocks Echo Request or Echo Reply.
- A router rate-limits ICMP replies.
- The path experiences packet loss or transient outage.
- The host is busy and delays ICMP processing.
- The destination address is wrong or the wrong IP version was chosen.

A failed ping is evidence that the Echo test received no reply, not absolute proof that the host does not exist or the application service is down.

## 6. How Does Traceroute Work?

**Traceroute** discovers routers along the path from source to destination by sending probes with progressively increasing TTL or Hop Limit values.

### 6.1. Incrementing TTL step by step

Traceroute sends the first probe with TTL/Hop Limit set to 1. The first router decrements it to 0, drops the probe, and returns Time Exceeded. Next, the tool sends probes with value 2, then 3, continuing until a reply comes from the destination or the maximum hop limit is reached.

```mermaid
flowchart TD
    A["Probe TTL/Hop Limit = 1"] --> B["Hop 1 router exhausts limit"]
    B --> C["ICMP Time Exceeded to sender"]
    C --> D["Probe TTL/Hop Limit = 2"]
    D --> E["Hop 1 forwards; Hop 2 exhausts limit"]
    E --> F["ICMP Time Exceeded to sender"]
    F --> G["Increment limit and continue"]
    G --> H["Destination replies or max hops reached"]
```

Each increment lets the probe travel one router farther under normal routing and reply conditions.

### 6.2. How does traceroute recognize reaching the destination?

Detection depends on the probe type:

- Classic UDP traceroute normally targets an unused high destination port. When the probe reaches the destination host, the host replies with Destination Unreachable, Port Unreachable.
- ICMP traceroute sends Echo Requests; the destination replies with Echo Reply.
- TCP traceroute sends TCP SYN to a port; the destination may reply with SYN-ACK if open or RST if closed.

Once a reply confirms the probe reached the destination, traceroute stops.

### 6.3. Per-hop RTT

Traceroute typically sends multiple probes per TTL/Hop Limit and measures elapsed time from the sender until the corresponding router replies. Therefore, the time columns show RTT to that hop, not the individual forwarding delay inside that router.

A later hop's RTT does not have to be strictly higher than an earlier hop's sample. Routers may give ICMP replies lower priority than transit forwarding, and the ICMP reply's return path may differ from the probe's outbound path.

## 7. Traceroute Probe Types

Not every traceroute implementation uses the same packet type. This explains why two tools can yield different results on the same network.

### 7.1. UDP traceroute

Many Unix/Linux traceroute versions default to sending UDP packets to high ports, typically starting from a tool-selected port range.

- Intermediate routers whose TTL expires return ICMP Time Exceeded.
- The destination host receives UDP on an unserved port and usually replies with ICMP Port Unreachable.
- If a firewall blocks UDP or ICMP, some hops may not appear.

### 7.2. ICMP Echo traceroute

Some tools send ICMP Echo Requests with incrementing TTL/Hop Limit. Intermediate routers return Time Exceeded; the destination returns Echo Reply.

On Linux, you can select this mode with the `-I` option on supporting traceroute versions.

### 7.3. TCP traceroute

TCP traceroute sends a TCP SYN to a specific port, often the target service port such as 443. This is useful when the network permits TCP to the service but blocks UDP or Echo.

- Intermediate routers may still return ICMP Time Exceeded.
- A destination with an open port can reply with SYN-ACK.
- A destination with a closed port can reply with RST.
- Firewalls may silently drop the probe or return a rejection message.

TCP traceroute tests a path with traffic closer to real application connections, though it still does not guarantee real application requests take the identical path or policy.

### 7.4. Paris traceroute and load balancing

Networks may use ECMP or per-flow load balancing. If traceroute probes vary header fields used in flow hashing, probes can take different paths and produce an inconsistent hop map.

Paris traceroute keeps flow-identifying header fields constant across probes to avoid steering individual probes down separate branches. Even so, routes can still shift over time or due to network policy.

## 8. Running Traceroute and Reading Output

### 8.1. Linux

```bash
# Default traceroute per system implementation
traceroute 203.0.113.10

# Use ICMP Echo probes
traceroute -I 203.0.113.10

# Use TCP SYN probes to HTTPS port
traceroute -T -p 443 203.0.113.10

# tracepath can also display path info and PMTU
tracepath 203.0.113.10
```

Options and probe modes depend on implementation. Some systems require installing the traceroute package or appropriate privileges.

### 8.2. Windows

```powershell
# IPv4 traceroute
tracert -4 203.0.113.10

# IPv6 traceroute
tracert -6 2001:db8::10

# Trace path and estimate per-hop loss
pathping 203.0.113.10
```

`tracert` on Windows typically uses ICMP Echo Requests with incrementing TTL. `pathping` adds an observation phase to estimate per-hop loss; routers that do not reply to ICMP can still skew interpretation.

### 8.3. Sample traceroute output

```text
traceroute to 203.0.113.10, 5 hops max
 1  192.0.2.1       1.2 ms  1.1 ms  1.3 ms
 2  198.51.100.9    8.4 ms  8.1 ms  8.6 ms
 3  *               *       *
 4  203.0.113.10   22.3 ms 21.9 ms 22.5 ms
```

This is illustrative data:

- Hops 1 and 2 answered the probes.
- Hop 3 did not answer within the timeout; it may filter or rate-limit ICMP, or the probe/reply was lost.
- Hop 4 is the destination and responded, so traceroute completed.
- The ~22 ms RTT at the destination hop is the round-trip time from source to destination, not the sum of columns at hops 1, 2, and 4.

### 8.4. What do asterisks mean?

An asterisk `*` usually means the probe received no valid reply before timeout. Causes may include:

- The router does not generate ICMP Time Exceeded.
- A firewall or ACL blocks the probe or returning ICMP message.
- The router rate-limits control-plane responses.
- The probe or reply packet was dropped.
- The reply's return path had an issue.

If hop 3 shows `*` while hop 4 and the destination reply, you cannot conclude hop 3 is dropping transit traffic. The router may be forwarding packets normally while not replying to probes.

## 9. Traceroute with IPv6

IPv6 uses Hop Limit instead of TTL. The traceroute mechanism remains similar: send probes with incrementing Hop Limit and await ICMPv6 Time Exceeded from intermediate routers.

### 9.1. ICMPv6 Time Exceeded

When Hop Limit expires during forwarding, an IPv6 router drops the packet and may send ICMPv6 Type 3 Code 0 back to the source. Traceroute uses this message's source address to display the hop.

### 9.2. Command examples

```bash
traceroute -6 2001:db8::10
```

On Windows:

```powershell
tracert -6 2001:db8::10
```

Command names and flags vary across distributions and operating systems. Use the IPv6-capable traceroute binary if the default tool does not support it.

### 9.3. Do not block ICMPv6 indiscriminately

ICMPv6 serves more than ping and traceroute. Neighbor Discovery, Packet Too Big, and other control messages depend on ICMPv6 for IPv6 to function correctly.

Firewalls should filter by appropriate type and code per policy rather than blocking all ICMPv6. Blocking Packet Too Big can break Path MTU Discovery, causing connections to hang or pass only certain packet sizes.

## 10. Limitations and Interpreting Results

Ping and traceroute are helpful observational tools, but they do not reveal complete network state.

### 10.1. ICMP can be filtered or rate-limited

Routers may prioritize forwarding data packets over generating ICMP Time Exceeded. A busy router might reply slowly or skip some probes while still forwarding transit traffic normally.

A firewall might allow TCP 443 while blocking Echo Requests or UDP probes. In that case, TCP traceroute may reach farther than ping or UDP traceroute.

### 10.2. Return paths can differ

Traceroute receives replies from routers or hosts back to the sender. IP networks can route asymmetrically: probes take one path, while ICMP replies return via another.

Measured RTT therefore covers both outbound and return paths. It does not reveal exact one-way latency at a hop.

### 10.3. Load balancing changes paths

ECMP or policy routing can select next hops per flow. Different probes may take different branches; traceroute can display routers that do not lie on a single linear path.

Keeping flow identifiers stable, running multiple times, and comparing over time reduce confusion, though they do not eliminate all route variation.

### 10.4. Router RTT is not forwarding latency

Routers replying to ICMP process control-plane packets under separate priority policies. RTT to a router can exceed the next hop's or destination's RTT without implying that router is slowing transit traffic.

If RTT increases at one hop and stays high across all subsequent hops, that warrants closer investigation. If only one hop shows high RTT while later hops drop back down, the router may simply respond slowly to ICMP.

### 10.5. Initial TTL is not always known

Ping may show the remaining TTL of an Echo Reply. Without knowing the initial TTL set by the destination host, you cannot determine the exact hop count solely from the remaining value. Operating systems often use common defaults, though those should not be treated as guaranteed rules.

### 10.6. Traceroute does not measure bandwidth

Traceroute mainly reports per-hop responses and RTTs to those hops. It does not directly measure throughput, application packet loss, or quality across all flows. To test throughput, use suitable tools like iperf and application-level tests.

## 11. ICMP Errors and Path MTU Discovery

Some critical ICMP messages are unrelated to ping/traceroute directly but explain why blocking all ICMP is harmful.

### 11.1. IPv4 Fragmentation Needed

When a router needs to forward an IPv4 packet larger than the next link's MTU and fragmentation is forbidden (e.g., DF bit set), the router can send ICMP Destination Unreachable, Code 4 (Fragmentation Needed). The sender uses this info to shrink packet size.

### 11.2. IPv6 Packet Too Big

IPv6 routers do not fragment packets on the sender's behalf. If a packet exceeds the next link's MTU, the router sends ICMPv6 Packet Too Big. The sender adjusts packet size or PMTU based on the message received.

### 11.3. Relevance to diagnostics

If small ping payloads succeed while large application transfers hang, check PMTU, ICMP Fragmentation Needed/Packet Too Big, firewalls, and tunnel overhead. Small pings do not prove packets of all sizes can get through.

## 12. Diagnostic Workflow Using Ping and Traceroute

When users report inability to reach a service, check layer by layer and keep destination, IP version, and traffic type consistent when comparing.

1. Confirm whether the hostname resolves to an IPv4 or IPv6 address.
2. Ping the gateway or a permitted internal address to test local access.
3. Ping the destination address if network policy permits ICMP Echo.
4. Run traceroute/tracert to see how far hops reply.
5. If UDP/ICMP probes are blocked, try TCP traceroute to the service port.
6. Test actual connectivity via TCP to the target port or using an application client.
7. Compare results over time to spot transient faults or route shifts.
8. Check firewalls, NAT, ACLs, routes, and interface statistics where you have administrative access.

### 12.1. Analysis example

Suppose:

- Ping to gateway succeeds.
- Ping to server fails.
- UDP traceroute stops at hop 2.
- TCP traceroute to port 443 reaches the server and HTTPS works.

This pattern suggests ICMP Echo or UDP probes are filtered along part of the path while TCP 443 is permitted. You cannot conclude the server is down solely from failed pings.

Conversely, if TCP 443 also times out and traceroute stops in the same area, check routes, ACLs, firewalls, and link state there. Traceroute only narrows the area; device logs or other measurements are needed to pinpoint the cause.

### 12.2. Recording test conditions

When reporting an incident, record:

- Timestamp and timezone.
- Destination IP address and IPv4/IPv6 version.
- Probe count, interval, and timeout.
- Payload size if altered.
- Traceroute mode: UDP, ICMP, or TCP; destination port if TCP.
- Full output, not just the final hop line.
- Source network, VPN, interface, and location where the test ran.

These details allow comparing runs and prevent drawing conclusions from tests with differing conditions.

## 13. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "Ping uses TCP to test a host." | Ping normally uses ICMP Echo Request/Reply; it does not directly test a TCP port. |
| "No ping reply means the host is down." | ICMP may be filtered by a firewall, rate-limited, or replies lost; test application traffic. |
| "TTL is the number of seconds a packet stays alive." | In modern networks, TTL is decremented by at least one per hop and acts as a forwarding hop limit. |
| "IPv6 also has a TTL field." | IPv6 uses Hop Limit to cap the number of hops. |
| "Traceroute measures a router's isolated processing time." | It measures RTT from source to router and back, including the return path and control-plane handling. |
| "Asterisks at a hop prove that router is dropping packets." | The router may forward traffic normally while not replying to probes or having ICMP filtered. |
| "A later hop's RTT must exceed the previous hop's." | Return paths and ICMP reply priorities differ; RTTs do not have to increase monotonically. |
| "All traceroutes use UDP." | Tools can use UDP, ICMP Echo, or TCP probes. |
| "Traceroute shows a single permanent path." | ECMP, policy routing, and route changes can send probes across multiple branches. |
| "Blocking all ICMPv6 does not affect IPv6." | ICMPv6 supports Neighbor Discovery, Packet Too Big, and other essential functions. |
| "Small ping payloads succeeding mean large packets also pass." | MTU/PMTU issues can break large packets even when small Echo probes succeed. |
| "Remaining TTL in ping reveals the exact router count." | You need the initial TTL; otherwise, you can only guess based on common defaults. |

## 14. Self-Check Questions

**Question 1.** What role does ICMP play in IP?

**Answer:** ICMP carries control and error-reporting messages helping hosts/routers communicate forwarding status, reachability, and certain packet issues.

**Question 2.** What are the Types for ICMPv4 Echo Request and Echo Reply?

**Answer:** Echo Request is Type 8 Code 0; Echo Reply is Type 0 Code 0.

**Question 3.** What are the Types for ICMPv6 Echo Request and Echo Reply?

**Answer:** Echo Request is Type 128 Code 0; Echo Reply is Type 129 Code 0.

**Question 4.** What does a router do when TTL or Hop Limit expires?

**Answer:** The router drops the packet and typically sends ICMP Time Exceeded back to the source if permitted and able to generate a reply.

**Question 5.** Why does a packet with TTL equal to 1 usually not pass the first router?

**Answer:** The router decrements TTL when forwarding; value 1 becomes 0, so the packet is dropped at that router.

**Question 6.** Does ping measure RTT or one-way latency?

**Answer:** Ping measures RTT, the elapsed time from sender to destination and back to sender.

**Question 7.** How does traceroute discover hops?

**Answer:** By sending probes with incrementing TTL/Hop Limit; routers where the value expires return ICMP Time Exceeded, allowing the sender to identify each hop.

**Question 8.** Why can traceroute display `*` at one hop yet still reach the destination?

**Answer:** A router may not reply or may rate-limit control-plane ICMP while still forwarding packets; subsequent probes can still reach the destination.

**Question 9.** What reply type does UDP traceroute typically receive when a probe hits an unopened UDP port on an IPv4 destination?

**Answer:** Typically ICMP Destination Unreachable, Code 3 (Port Unreachable).

**Question 10.** Why should all ICMPv6 not be blocked?

**Answer:** ICMPv6 also supports Neighbor Discovery and Path MTU Discovery; blocking it indiscriminately can break IPv6 operation.

## Key Takeaways

ICMP supports IP with control and error messages. Ping uses Echo Request/Reply to measure RTT and response rate; results do not prove a specific TCP service is running. IPv4 uses TTL and IPv6 uses Hop Limit; routers decrement this field when forwarding and drop packets when it expires, typically returning ICMP Time Exceeded.

Traceroute steps up TTL/Hop Limit incrementally to elicit replies from intermediate routers. Tools can use UDP, ICMP Echo, or TCP probes; asterisks usually mean only that no reply arrived within the timeout. Per-hop RTT is the round-trip time to that hop, not forwarding processing time. Firewalls, rate limiting, ECMP, and asymmetric routing can make outputs incomplete. When diagnosing, combine ping/traceroute with live TCP/UDP checks, routes, firewalls, PMTU, and network device telemetry.
