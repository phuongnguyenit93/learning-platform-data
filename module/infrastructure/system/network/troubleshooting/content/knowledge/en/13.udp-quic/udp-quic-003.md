# Reading ICMP Port Unreachable and Limits When No Error Message Arrives

A client sends a UDP packet to a service and receives no response. After two seconds, the tool reports *timeout*. Is the destination port closed? **Not yet conclusive.** UDP has no connection handshake equivalent to TCP SYN/SYN-ACK; an application may receive a packet without replying, an intermediate device may drop packets silently, or an ICMP error message may never make it back. Conversely, when a packet capture shows **ICMP Destination Unreachable – Port Unreachable**, you have a more specific error signal, yet you still need to verify who emitted it and which UDP packet it relates to.

This lesson belongs to the **UDP and QUIC** chapter of the **NETWORK_TROUBLESHOOTING** module. Learners will practice accurately interpreting ICMP Port Unreachable, distinguishing it from timeouts and other ICMP types, and tracing DNS/UDP and QUIC/HTTP/3 through packet captures, routes, and logs. The focus is **evidence at the exact protocol layer and observation point** before changing firewall, NAT, DNS, or service configurations on guesswork.

> **Example scope:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation address ranges. `dns.example.test` and `api.example.test` are also illustrative names. Replace them with targets **authorized for testing** and real IPs before running commands. Do not treat timeouts to documentation IPs as live network results.

## 1. What Does UDP Say and Not Say?

UDP (User Datagram Protocol) provides **datagram** transport with source/destination ports and a checksum, yet the protocol itself **establishes no session, provides no delivery acknowledgment, does not retransmit automatically, and guarantees neither ordering nor delivery**. Protocols running above it can implement reliability themselves: DNS often relies on resolver/client retries; QUIC implements ACKs, loss recovery, and congestion control at the transport layer over UDP.

~~~mermaid
flowchart LR
    A["Client application"] -->|"UDP datagram to IP:port"| R["Router / firewall / NAT"]
    R --> B["Target host"]
    B -. "App exists and chooses to reply" .-> A
    B -. "No matching receiving socket: may send ICMP Port Unreachable" .-> A
    R -. "Policy drop or no route: may return nothing" .-> A
~~~

Three distinct observations to separate:

| Client-Side Observation | What Can Be Concluded | What **Cannot** Yet Be Concluded |
| --- | --- | --- |
| Received a valid **application response** matching the request | A two-way exchange path for **that protocol** worked at measurement time | All UDP/QUIC traffic or all endpoints are healthy |
| Received **ICMP Port Unreachable** related to the UDP packet | A device along the return path reported inability to deliver the packet to that port/destination in that context | All routers along the route are broken; target application is definitely dead |
| Received neither application response **nor** ICMP | No reply seen during the measurement window | Port is open, port is closed, datagram reached target, or firewall is filtering |

Similarly, the `sendto()` API returning success usually means the OS **accepted the datagram for outbound processing**; it does not guarantee delivery to the target application. Calling `connect()` on a UDP socket on Linux/Windows typically sets a default peer and filters/defaults send/receive handling; it **is not a network connection handshake** like TCP.

## 2. ICMP Port Unreachable: Identifying the Right Type, Code, and IP Family

**ICMP is IP's control/error-reporting protocol**, distinct from UDP. A UDP packet arriving where no matching socket or application listens on the destination port can trigger an ICMP Port Unreachable response. Security devices may also actively generate rejection messages; the source IP of the ICMP packet is not always the application target host.

| IP Family | Message | Type | Code | Basic Meaning |
| --- | --- | ---: | ---: | --- |
| **ICMPv4** | Destination Unreachable | **3** | **3** | Port Unreachable |
| **ICMPv6** | Destination Unreachable | **1** | **4** | Port Unreachable |
| ICMPv4 | Destination Unreachable | 3 | 4 | Fragmentation needed and DF set; path MTU related, **not port** |
| ICMPv6 | Packet Too Big | 2 | 0 | Packet exceeds path MTU; PMTU related, **not port** |
| ICMPv4 | Time Exceeded | 11 | 0 | TTL expired in transit; commonly seen in traceroute |
| ICMPv6 | Time Exceeded | 3 | 0 | Hop limit exceeded in transit; commonly seen in traceroute |

Notice that **ICMPv4 type 3/code 3 differs from ICMPv6 type 1/code 4**. Remembering only “type 3 is Port Unreachable” leads to misreading: in IPv4, type 3 is the entire **Destination Unreachable group**, whereas in IPv6, type 3 is **Time Exceeded**.

Abbreviated IPv4 example:

~~~text
T = 0 ms:  Client 192.0.2.10:53000  -> Server 198.51.100.20:9999  UDP
T = 9 ms:  Server 198.51.100.20     -> Client 192.0.2.10        ICMP
           Type 3 (Destination Unreachable), Code 3 (Port Unreachable)
           ICMP payload quotes part of the offending UDP packet
~~~

This is **illustrative output**. On a live network, verify the response matches the packet sent; looking only at close timestamps without checking ICMP contents is insufficient.

### 2.1. ICMP Reports an Error for a Specific Packet, Not a Verdict on the Whole Service

An ICMP error message typically carries part of the **offending IP packet**, including the IP header and leading payload bytes so the client can match it to the original datagram. For UDP, the critical fields are:

- Source/destination IPs **inside the quoted excerpt** of the failed packet.
- Protocol `UDP`, plus source and destination ports if the excerpt is long enough.
- The **outer ICMP packet's source IP** — the device reporting the error.
- Type, code, timestamp, capture interface, and NAT context.

A firewall or router may reply using its own interface/loopback address. Therefore, **the ICMP source IP does not necessarily equal the UDP datagram's destination IP**. Paths with NAT can make addresses/ports inside the quoted packet differ from pre-NAT values; correlate the 5-tuple with NAT tables/logs if needed.

### 2.2. Common Causes of Port Unreachable

1. A unicast datagram actually reached the host, yet no matching UDP socket is listening on that IP:port.
2. The service only binds to another interface/IP; for instance, the server binds `127.0.0.1:9999` while packets arrive at `198.51.100.20:9999`.
3. A firewall/host policy chooses **reject** via ICMP Port Unreachable instead of silent drop; behavior depends on platform and rule.
4. NAT/port-forwarding lacks a matching mapping, or an intermediate device actively returns ICMP on behalf of the target host.
5. The service restarted, closed its socket, or changed ports between the probe and the reply.

**Insufficient to conclude:** “the application stopped running.” You must verify the exact IP address, IP family, namespace, socket binding, timing, and ICMP-emitting device.

## 3. How Does ICMP Port Unreachable Differ From “No Response”?

~~~mermaid
flowchart TD
    A["Send an authorized UDP datagram test"] --> B{"Did client receive a response?"}
    B -- "Application response" --> C["Check payload/protocol, source, and timing"]
    B -- "ICMP Port Unreachable" --> D["Inspect ICMP source IP, type/code, quoted packet, NAT"]
    B -- "No response" --> E["Port state unknown; need another observation point"]
    E --> F["Check client/server captures, two-way routes, ACL/NAT, UDP listeners"]
    D --> G["Correlate socket bind / firewall reject / service"]
    F --> H["Conclude based on evidence at the exact hop"]
    G --> H
~~~

Not receiving ICMP **does not prove a UDP port is open**. There are many valid reasons no message arrives:

| Scenario | Why Is There No ICMP? | How to Gather Evidence |
| --- | --- | --- |
| Service receives datagram but **needs no reply** | One-way protocol, invalid packet, or app drops request | Server capture, request counters, parser or application logs |
| Intermediate firewall uses **DROP** | Rule silently discards packets without generating ICMP | Rule counters/traces, pre- and post-firewall captures |
| Router or host **rate-limits ICMP** | Error messages are throttled to protect the control plane | Compare limited samples, check logs/rate-limit counters if available |
| **ICMP return path is blocked** | ICMP may be emitted yet fail to reach the client | Capture near ICMP emitter and at client; inspect return routes |
| **NAT/conntrack handles it unexpectedly** | Quoted excerpt mismatches mapping or policy blocks ICMP return | NAT translation/session logs, pre/post-NAT tuples |
| **Rules omit ICMP in certain cases** | Certain broadcast/multicast destinations, malformed packets, or non-initial fragments typically do not trigger ICMP errors; details vary by IPv4/IPv6 | Check address type, packet format, protocol settings, and capture point |
| **App/OS does not surface the error** | ICMP reaches host but isn't surfaced immediately to the UDP tool, or correlates to another socket | Client-side packet capture, `recvmsg()`/socket error if app supports it |
| **Route or link failure** | Packet fails to reach destination and intermediate devices generate/emit no observable message | Interface counters, routes, ARP/ND, hop-by-hop captures |

Rules suppressing ICMP errors in certain cases help prevent reflection/error storms. Do not apply these rules blindly to assert that **no** multicast or large datagram can ever produce an ICMP notice: for example, **ICMPv6 Packet Too Big** has contextual exceptions. For any specific investigation, examine the **exact IP family and packet type**.

### Why Sending Rapid Bursts Makes the Test Less Reliable

Firing high-rate UDP probes can trigger ICMP rate limiting, firewall IPS, or anti-abuse policies. The more you send, the more likely you are to **stop receiving ICMP**, producing false conclusions about target state. Limit probe count, interval, TTL, and scope; send only to services/devices authorized for testing.

## 4. Why Does UDP Being “Handshake-Free” Matter in Diagnostics?

TCP SYN receives SYN-ACK or RST in many cases, whereas UDP has no transport-layer equivalent. The outcome of a program sending UDP depends on the **application protocol**:

- **DNS over UDP/53:** client sends a DNS query with transaction ID, QNAME, and QTYPE; if the resolver works and accepts the query, it typically returns a corresponding DNS response (NOERROR, NXDOMAIN, SERVFAIL, REFUSED...). Timeouts differ from RCODEs.
- **Syslog UDP/514:** a log datagram can be received with no protocol-required reply. No response from the server does not prove the port is closed.
- **RTP/voice or sensor telemetry:** may be one-way; rely on packet counts and jitter/loss reported by the application/receiver, not a single `nc -u` probe.
- **QUIC/HTTP/3 over UDP/443:** QUIC has handshakes, ACKs, and error control at the **QUIC layer**, even though UDP has no TCP handshake. The client expects valid QUIC responses during session setup, not merely an ICMP packet.

Distinguish **“no application-layer response”** from **“no ICMP error.”** Both can happen together, yet they are two different kinds of evidence.

### Some Tools Unreliably Report “UDP Port Open” When No Response Arrives

Many UDP probing tools cannot confirm a port is open simply because `sendto()` returned no error. For instance, UDP modes across `nc`/`netcat` variants differ, and `nc -u -z` may report success before any ICMP returns or have no way to determine whether the target received anything. In port-scanning terminology, *open|filtered* means **cannot distinguish** an open-but-silent port from a firewall-filtered port; it is not confirmation that the port is open.

**Better method:** send a protocol-valid request with a defined response, or inspect captures/counters/logs on the receiving side. To verify UDP syslog, check that the syslog server **recorded the exact message and timestamp** rather than waiting for syslog to reply.

## 5. Reading ICMP Port Unreachable in a Packet Capture

### 5.1. Capturing on a Linux Client

Select an **interface and target authorized for testing**; verify the actual IP/interface first. Example:

~~~bash
# Read source IP, egress interface, and expected route:
ip -br address
ip route get 198.51.100.20

# Capture a limited number of ICMPv4/ICMPv6 and UDP packets (may require sudo).
# Change interface as needed; -i any has limitations on Layer 2 details.
sudo tcpdump -ni any -vv -c 80 \
  '(icmp or icmp6 or udp port 9999)'

# If testing only DNS or QUIC, restrict further to authorized ports:
sudo tcpdump -ni any -vv -c 80 \
  '(icmp or icmp6 or udp port 53 or udp port 443)'
~~~

The filter `udp port 443` shows **UDP packets carrying QUIC or another UDP protocol**; it does not automatically prove QUIC was decoded. In BPF, `icmp` is ICMPv4; `icmp6` is ICMPv6 when supported by the tool/libpcap. Capturing on `any` on Linux uses cooked capture, omitting full MAC/VLAN details; it also does not automatically see traffic in other network namespaces unless captured at the right observation point.

### 5.2. Distinguishing Fields in Wireshark

Reference display filters:

~~~text
# ICMPv4 Destination Unreachable / Port Unreachable
icmp.type == 3 && icmp.code == 3

# ICMPv6 Destination Unreachable / Port Unreachable
icmpv6.type == 1 && icmpv6.code == 4

# All UDP, or focused on UDP/53 and UDP/443
udp
udp.port == 53
udp.port == 443

# IPv4 fragmentation needed (PMTU), DIFFERENT from Port Unreachable
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big (PMTU), DIFFERENT from Port Unreachable
icmpv6.type == 2
~~~

In Wireshark, each line above is an **independent filter**; lines starting with `#` are explanatory comments in documentation, **not** an expression to paste wholesale into the Display Filter bar.

When inspecting an ICMP Port Unreachable packet, record:

1. **Outer IP source/destination:** who sent the error notice and to whom?
2. **ICMP type/code:** is it actually Port Unreachable, or Time Exceeded/Packet Too Big?
3. **Quoted original IP/UDP packet:** source/dest IP, source/dest UDP port, IP family; does it match the datagram sent?
4. **Timestamp and interface:** when was the packet sent, when did ICMP arrive; are NAT, tunnels, proxies, or firewalls in the path?
5. **Frequency:** one notice for one packet does not prove all packets to that port are rejected.

### 5.3. Why Does an ICMP Message Sometimes Fail to Match a Request?

- The ICMP packet may arrive **late** after the application already retried on a different source port or closed the socket.
- ICMP may be emitted by an intermediate router, quoting a pre- or post-NAT packet, so inner addresses do not immediately match the client capture.
- The packet capture may have started mid-session, captured only a truncated excerpt, or had correlation complicated by offload/tunneling.
- Multiple UDP requests may share the same source port; use timestamps and application payload/transaction IDs where appropriate.
- The outer ICMP source IP may not be the target endpoint; do not blame the server just because its IP is in the URL.

A tool displaying `Connection refused` over UDP may be reflecting **asynchronous ICMP errors** delivered by the kernel. This is useful, yet you must know which socket/API and which send triggered the error; OS notifications **do not always map one-to-one** to the latest application request.

## 6. Hands-On: Distinguishing DNS/UDP Timeout From ICMP Port Unreachable

DNS is a fitting example because UDP requests typically expect structured replies. Before running, confirm the resolver IP is authorized for queries, internal DNS policies, and observation rights.

~~~bash
# 10.0.0.53 is a SIMULATED internal resolver.
# Single UDP/53 query with bounded timeout and tries.
dig @10.0.0.53 example.com A +time=2 +tries=1

# Control check using DNS over TCP/53 (only if server/policy permit).
dig +tcp @10.0.0.53 example.com A +time=2 +tries=1

# Inspect route to DNS server (does not prove UDP/53 is allowed):
ip route get 10.0.0.53
~~~

### Separating Four Cases

| Observed Result | Grounded Interpretation | What to Check |
| --- | --- | --- |
| UDP gets DNS response `NOERROR`, `NXDOMAIN`, `SERVFAIL`, or `REFUSED` | The resolver **replied at the DNS layer**; it is not a timeout | QNAME/QTYPE, RCODE, answer, authoritative/recursive policy |
| UDP gets ICMPv4 type 3/code 3 quoting UDP/53 to exact resolver | A reply reported UDP cannot be delivered to port 53 along that path | ICMP emitter IP, DNS socket bound UDP/53, firewall reject, NAT |
| UDP times out, but TCP/53 returns a DNS response | **A protocol-level difference exists**; UDP drop point not yet pinned | Firewall UDP 53, UDP DNS listener, return path, DNS rate limit |
| Both UDP and TCP time out with no ICMP | Cannot yet distinguish host down, bad route, firewall drop, or silent DNS process | Client/server captures, ARP/ND, routes, ACLs, listeners, logs |

**TCP/53 working does not imply UDP/53 works**, and vice versa. The two are distinct transports that firewalls/applications may handle differently; for large answers or the truncated (TC) flag, DNS may switch from UDP to TCP. Do not modify DNS records if observations show UDP packets aren't even reaching the resolver.

To inspect UDP sockets on an authorized Linux DNS server:

~~~bash
# View UDP listeners with PID/process when privileged:
sudo ss -lunp

# Filter only sockets bound to port 53 in current namespace:
sudo ss -lunp '( sport = :53 )'

# Read aggregate UDP counters; snapshots must be compared over time:
nstat -az
~~~

`ss` showing a UDP socket on `127.0.0.1:53` **does not mean** the resolver accepts packets sent to `10.0.0.53:53`. Check the actual bind address, namespace, firewall, and server-side packet capture. On systems using DNS proxies, containers, or service meshes, the real socket may live in another component.

## 7. On Windows: Tool Limitations When Testing UDP

In PowerShell, read-only state checks include:

~~~powershell
# View local UDP sockets/endpoints and owning PID:
Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

# Filter if host runs a UDP/53 service:
Get-NetUDPEndpoint -LocalPort 53

# Query DNS via Windows configured resolver:
Resolve-DnsName -Name example.com -Type A

# Query a specific resolver on an authorized network:
Resolve-DnsName -Name example.com -Type A -Server 10.0.0.53

# Tests TCP 443 ONLY; DO NOT use this result to conclude on UDP/443:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

`Get-NetUDPEndpoint` shows UDP endpoints **on the local machine running the command**, not open ports on a remote server. `Test-NetConnection -Port` tests **TCP**; changing the port number does not turn it into a UDP probe.

If DNS from PowerShell fails, distinguish **valid DNS RCODEs**, timeouts, and transport errors. When proof of ICMPv4/ICMPv6 is needed, use organization-approved capture tools such as Wireshark or built-in Windows tracing per operational guidelines. Do not conclude “the UDP port is open” simply because a PowerShell command completed without error if no application response was received.

## 8. UDP Traceroute: Port Unreachable Is Sometimes a *Success* Signal

A common point of confusion is **classic UDP traceroute**, which sends probes to high UDP ports with incrementing TTLs. Intermediate routers typically return **ICMP Time Exceeded** when TTL expires; once a probe reaches the destination host and **no UDP listener exists on the probed high port**, the target host itself may return **ICMP Port Unreachable**. Traceroute uses this message to recognize it has **reached the destination**.

~~~text
TTL=1: Client -> R1                 R1 -> Client: ICMP Time Exceeded
TTL=2: Client -> R1 -> R2           R2 -> Client: ICMP Time Exceeded
TTL=3: Client -> R1 -> R2 -> Host   Host -> Client: ICMP Port Unreachable
                                      ^ can be the UDP traceroute arrival signal
~~~

**That does not mean “the server has no Internet” or “all services are down.”** It only means the UDP probe received a reply stating it could not be delivered to the probed UDP port (assuming the source and quoted packet match the target host). Services on HTTPS/TCP/443 or QUIC/UDP/443 can still be completely healthy.

On Linux, some traceroute implementations support:

~~~bash
# Command structure example; replace doc IP with authorized test target.
traceroute -n -q 3 -w 2 198.51.100.20

# To compare with a TCP/443 probe method:
traceroute -n -T -p 443 -q 3 198.51.100.20
~~~

`-n` disables reverse DNS, `-q` limits probes per TTL, and `-w` sets timeout (units vary by tool). TCP traceroute uses a different protocol and can traverse different firewalls/ECMP paths; differing from UDP traceroute is not a contradiction. On Windows, traditional `tracert` uses ICMP Echo rather than high UDP ports. When reporting, always record **tool, version, probe mode, and port**.

## 9. QUIC Over UDP/443: Absence of ICMP Proves Nothing

**QUIC** is a modern transport protocol running on UDP, providing integrated TLS 1.3 encryption, multiplexed streams, ACKs, and packet loss recovery/congestion control. **HTTP/3** uses QUIC; traditional HTTP/2 usually runs over TLS/TCP. Even when calling the same HTTPS API, the UDP/443 and TCP/443 paths may be governed by different policies.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Gateway / Firewall
    participant S as QUIC/UDP 443 Server
    C->>F: UDP/443 QUIC Initial
    F->>S: Forward Initial if policy permits
    S-->>F: QUIC Initial/Handshake or Retry/Version Negotiation as appropriate
    F-->>C: Valid QUIC response
    Note over C,S: QUIC/TLS handshake and validation complete per protocol
    C->>S: HTTP/3 request (once session supports it)
    S-->>C: HTTP/3 response
~~~

The diagram shows an **illustrative success flow**; actual paths may traverse load balancers/CDNs, NAT, proxies, or retries.

### Signals to Distinguish

| Signal in Client/PCAP | What It Supports | What Remains Unproven |
| --- | --- | --- |
| Client sends **QUIC Initial** on UDP/443 | Application **attempted** to initiate QUIC to an IP | Packet reached server, port is open, or QUIC handshake succeeded |
| ICMP Port Unreachable matching Initial | Responding device reported inability to deliver to target UDP port in that context | QUIC server is definitely off; check ICMP source IP and NAT |
| No ICMP and no QUIC response | No response observed | UDP blocked, server silent, broken return path, rate limit, incompatible QUIC, or MTU |
| Valid **Version Negotiation** | QUIC server/endpoint replied regarding version request (verify validity and context) | HTTP/3 established successfully |
| Valid **Retry** | Endpoint asks client to validate address/continue handshake per QUIC mechanism | HTTP/3 application is working |
| QUIC **CONNECTION_CLOSE** | Peer is closing the connection for a QUIC reason, if decryptable and trusted | Necessarily a firewall/closed UDP port |
| HTTP/3 returns valid response | One QUIC and HTTP/3 session to the tested target worked | All UDP networks are healthy or other paths lack errors |

Lack of **ICMP Port Unreachable** is not proof of a successful QUIC handshake. A QUIC server can **remain silent on invalid datagrams** or ignore certain packets under anti-abuse policies. Conversely, packet loss or ICMP unreachable can affect QUIC, though QUIC has its own detection/recovery mechanisms.

### 9.1. Comparing HTTP/3 and HTTP/2 According to Tool Capability

On a system with a `curl` build supporting HTTP/3:

~~~bash
# Check if build supports HTTP/3; look for Features: HTTP3.
curl -V

# Run only if curl build supports --http3-only:
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# HTTP/2 control over TCP/TLS (if server and curl support it):
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

The hostname is an example; replace with a real authorized endpoint. `--http3-only` **is not available in every curl version/build**. Inspect `curl -V`, and log the protocol **actually negotiated**; `--http2` may not force HTTP/2 if the server lacks support. Furthermore, `curl` may use proxies, different DNS, or different CDN IPs; record **target IP, hostname/SNI, proxy, and timestamp** before comparing.

If HTTP/2 over TCP/443 succeeds while HTTP/3 over UDP/443 fails, the evidence only points to a **path/protocol difference**—do not yet conclude a firewall is blocking UDP. Check whether the server enables HTTP/3, QUIC version compatibility, ALPN/TLS, load, NAT, UDP port policy, whether Initial reaches the server, and whether replies return.

### 9.2. PMTU and Datagram Size: Do Not Confuse With Port Unreachable

QUIC has initial datagram size requirements and performs Path MTU Discovery by design. On paths with tunnels/overlays or low path MTU, UDP packets larger than the path capacity can blackhole or require **Packet Too Big/fragmentation needed** signaling for MTU discovery.

This is **not** ICMP Port Unreachable:

- **IPv4 Destination Unreachable type 3/code 4:** fragmentation required with DF set; PMTU related.
- **ICMPv6 Packet Too Big type 2:** reports packet size exceeds link MTU.
- **ICMP Port Unreachable:** IPv4 type 3/code 3 or IPv6 type 1/code 4; port delivery related.

Even **without** ICMP Packet Too Big, QUIC applications may use **Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** or other sizing strategies depending on implementation. Success with small UDP payloads **does not prove** large QUIC packets will pass reliably.

## 10. Combining Packet Captures, Sockets, and Firewall/NAT Logs

A firmer approach is tracking the **same datagram** across different observation points:

~~~mermaid
flowchart LR
    C["Client capture\nDid it emit UDP?"] --> F1["Firewall ingress\nDid it receive it?"]
    F1 --> F2["Firewall egress\nDid it forward it?"]
    F2 --> S["Server capture\nReceived on right port?"]
    S -. "Response / ICMP" .-> F2
    F2 -. "Return path" .-> C
~~~

Record source/destination IPs, ports, IP family, timestamps, actual path, NAT translations, policy actions, and matching replies. On a device, **ingress counters rising while egress counters do not** can signal a rule/drop to inspect; rule out offloading, queuing, misconfigured mirroring, and mismatched counters.

### 10.1. Observing on the Server

~~~bash
# On Linux server, read UDP listener state:
sudo ss -lunp

# Inspect UDP/443 listener if server actually serves QUIC:
sudo ss -lunp '( sport = :443 )'

# Capture bounded UDP/443 and ICMP on the actual interface:
sudo tcpdump -ni any -vv -c 100 \
  '(udp port 443 or icmp or icmp6)'
~~~

**Having a `:443` UDP listener does not prove HTTP/3 works**, as it could belong to another QUIC app or bind in a different namespace. **Having no UDP listener on the host also does not prove the service does not exist** if QUIC terminates on a load balancer/CDN, proxy, or another pod. Ask for the system architecture diagram and inspect where the connection actually terminates.

### 10.2. NAT and the Return Path

UDP datagrams are typically tracked by NAT/conntrack using tuples and timers; mappings can expire during traffic idle periods. If a client keeps a UDP session long-lived while NAT deletes the mapping, return packets may fail to route back even though the client considers the session active.

When an ICMP error returns, NAT/firewall devices must also **match the ICMP message to the original flow** via the quoted packet; ICMP tracking policies and support vary by platform. Absence of ICMP at the client may be a return-path issue or NAT policy rather than the destination host not emitting ICMP.

With stateful firewalls and asymmetric routing, returning UDP or ICMP packets may hit a different device lacking matching state. To evaluate properly, inspect **both directions at the same time**, not just a one-way `ip route get` on the client.

## 11. Five Evidence-Based Analysis Scenarios

### Case A — DNS/UDP 53 Receives Port Unreachable

**Simulated data:** client `192.0.2.10:53000` sends a UDP/53 DNS query to `198.51.100.20`; capture shows ICMPv4 type 3/code 3 emitted by `198.51.100.20`, quoting exact UDP source/dest. No UDP/53 socket is bound to the queried address on the target host.

**Assessment:** evidence aligns with DNS packets reaching the host with **no matching UDP listener**. Check the DNS service, bind address, namespace, host firewall, and restart timing. Do not alter DNS records or client caches when UDP cannot reach a valid resolver.

### Case B — UDP Does Not Reply Because a Firewall Silently Drops Packets

**Simulated data:** client sends UDP/9999; receives neither application response nor ICMP. Server capture sees no datagram; a `DROP UDP/9999` rule counter on an intermediate firewall increments at the matching timestamp and tuple.

**Assessment:** this is strong evidence of a **policy drop**, not “destination port open.” If that port is intended to be inaccessible, this may be **correct security behavior**. Only propose changes after verifying policy and obtaining approval.

### Case C — UDP Listener Exists, Yet Application Sends No Response

**Simulated data:** server has a UDP/514 socket, capture sees client syslog datagrams, and the log collector records the message; client sees neither ICMP nor UDP response.

**Assessment:** the application **received and processed** the traffic via a one-way mechanism. No response is **normal for this test**, and must not be called a two-way transaction timeout when the protocol requires no reply.

### Case D — TCP/443 Works, QUIC/UDP/443 Does Not Complete

**Simulated data:** `curl --http2` succeeds; `curl --http3-only` emits Initial but receives no QUIC response. Client sees no ICMP either. Server capture is unavailable, and it is unknown whether the server has HTTP/3 enabled.

**Assessment:** only proves the HTTP/2/TCP path works and **no valid QUIC outcome was achieved**. Check HTTP/3 capability, DNS/CDN endpoint, UDP policy, server bindings, QUIC logs, forward/return paths, and MTU. **Do not** conclude firewall drop or closed UDP port solely from missing ICMP.

### Case E — UDP Traceroute to Destination Triggers Port Unreachable

**Simulated data:** Linux traceroute sends UDP probes to high ports, hitting ICMP Time Exceeded from routers; the final hop returns ICMPv4 type 3/code 3 with a quoted packet matching the target. HTTPS over TCP/443 remains normal.

**Assessment:** ICMP Port Unreachable here **is the traceroute arrival signal for the probed high UDP port**, not an HTTPS connection fault. Record the probe method, and do not use high-port responses to infer the whole server is down.

## 12. Diagnostic Workflow Instead of Relying on Silence

~~~mermaid
flowchart TD
    A["Record app, IP:port, UDP/QUIC, source, and timestamp"] --> B["Confirm client actually emitted the datagram?"]
    B --> C{"Valid application response?"}
    C -- "Yes" --> D["Correlate payload, txn/connection ID, RTT, and logs"]
    C -- "No" --> E{"ICMP error related to datagram?"}
    E -- "Yes" --> F["Identify IPv4/v6 type-code, quoted UDP, ICMP source"]
    F --> G["Isolate closed host port / firewall reject / NAT / PMTU"]
    E -- "No" --> H["Unknown whether closed, filtered, or silent app"]
    H --> I["Capture client/server; check listeners, firewall/NAT logs, and two-way routes"]
    G --> J["Cross-check against design before changing"]
    I --> J
    D --> J
~~~

A practical workflow:

1. **Identify the exact protocol:** raw UDP, DNS/UDP, QUIC/HTTP/3, or other traffic; if using a domain name, record the A/AAAA IP **actually chosen**.
2. **Confirm outbound transmission:** did the client emit UDP, from which source IP/port, interface, and gateway; check routes and VPN/proxy if present.
3. **Classify the response:** application response, ICMP Port Unreachable, another ICMP error, or nothing. Record type/code strictly by **IPv4 or IPv6**.
4. **Match ICMP to the datagram:** inspect outer IP, quoted packet, pre/post-NAT 5-tuple, and timestamp. If unmatchable, only report “observed ICMP” rather than attributing it to the failing send.
5. **From silence, move to other observation points:** inspect packets at firewall ingress/egress and server; socket bindings, logs, counters, return path, ICMP rate limiting, and offloading.
6. **For QUIC**, inspect QUIC/handshake replies, client/server logs, and actual negotiated protocol; TCP/HTTP2 comparisons serve only as cross-protocol controls.
7. **For large packets/MTU**, separate Packet Too Big/fragmentation needed from Port Unreachable, avoiding lumping all ICMP type 3 messages into “port closed.”
8. **Conclude strictly at the evidence level:** host port has no listener, firewall reject/drop, blocked return path, or insufficient data; only modify policy/routing after cross-checking system requirements.

### Sample UDP/QUIC Incident Record

~~~text
Timestamp/timezone, source device, namespace/VPN/proxy:
Application and protocol: DNS/UDP, syslog, QUIC/HTTP3, other:
Source IP:port -> Dest IP:port, IPv4 or IPv6:
Hostname/QNAME if any, actual chosen IP:
Destination port and socket listener (bind IP, PID, namespace):
Client capture: UDP emitted? response/ICMP type-code? quoted packet?
Server capture: UDP received? response/ICMP emitted?
Firewall ingress/egress and NAT mapping/logs:
If QUIC: client Initial, Retry/VN/Handshake, HTTP3 negotiated?
If MTU: datagram size, ICMP PTB/fragmentation needed, tunnel:
Application transaction success/failure and corresponding logs:
Confirmed evidence:
Untested hypotheses and next measurements:
Approved change, verification criteria, rollback plan:
~~~

## 13. Self-Assessment Exercises

| Observation | Sound Conclusion or Reasonable Next Check |
| --- | --- |
| UDP sent to port 9999, `sendto()` succeeds, no response seen | Only know the kernel accepted the send; **no** proof server received it or port is open |
| Capture shows ICMPv4 type 3/code 3 quoting exact UDP/9999 | **Port Unreachable** in IPv4; verify ICMP emitter, listener, firewall reject, or NAT |
| Capture shows ICMPv6 type 1/code 4 | **Port Unreachable** in IPv6; different type/code from IPv4 |
| Capture shows ICMPv4 type 3/code 4 | **Fragmentation needed/DF set**, a PMTU issue; not a closed port |
| ICMPv6 type 3/code 0 appears in traceroute | **Time Exceeded**; do not confuse with Destination Unreachable |
| DNS resolver returns `NXDOMAIN` over UDP | A DNS response arrived; name does not exist in reply context, not a UDP timeout |
| UDP DNS times out, TCP/53 replies | Transport-specific difference; check UDP listener, firewall, NAT, and return path |
| UDP syslog recorded message on server, client sees no UDP reply | May be **expected one-way design**; server log proves receipt |
| TCP 443 works, QUIC UDP 443 gives no response and no ICMP | Unknown whether firewall drop or unsupported server; check QUIC Initial, endpoint, policy, and target capture |
| UDP traceroute receives ICMP Port Unreachable from target | High-port UDP probe likely **reached the target**; do not infer HTTP/3 is broken |
| Firewall has DROP rule for exact tuple and server sees no UDP | Strong evidence of policy drop; lack of ICMP is expected |
| No QUIC response for large datagrams while small packets pass | Check path MTU, tunnel overhead, ICMP PTB, and DPLPMTUD; do not yet blame port unreachable |

## 14. Key Takeaways

**ICMP Port Unreachable is a structured error response; missing ICMP is not a signal that a port is open.** IPv4 uses Destination Unreachable type 3/code 3; IPv6 uses type 1/code 4. Only by accurately reading the IP family, error source, quoted datagram contents, and NAT/return path can you correlate the error to a specific request.

For UDP, the most reliable answer is usually a **protocol-valid application response** or server-side proof of packet arrival. For QUIC, evaluate actual QUIC Initial/Handshake and HTTP/3 rather than using TCP/443 results or missing ICMP as proxy evidence. When no response arrives, check the exact port, protocol, two-ended captures, firewall/NAT, and logs; declare a fault only after proving where datagrams are rejected or lost, rather than changing configuration by guesswork.
