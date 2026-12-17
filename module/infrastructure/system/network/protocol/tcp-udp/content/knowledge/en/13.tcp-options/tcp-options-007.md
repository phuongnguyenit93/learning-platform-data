# Compatibility When Middleboxes Process TCP Options

TCP options extend TCP's capabilities without altering the application-layer byte-stream format. They are carried in the TCP header, typically negotiated in SYN/SYN-ACK, and can appear in subsequent segments. Firewalls, NATs, load balancers, proxies, or packet-inspection devices (middleboxes) may read, filter, strip, or modify these options. If a device handles them inconsistently, the two endpoints may disagree on negotiated capabilities, causing degraded performance, retransmissions, or connection failures.

Compatibility does not mean merely that the TCP handshake succeeds. A compatible path must also preserve the semantics of the options throughout the session, or intentionally terminate two separate connections if the middlebox acts as a proxy. This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, helping you understand TCP options, handshakes, retransmissions, and packet analysis to pinpoint where failures occur.

## Objectives

After this lesson, you will be able to:

- Explain where TCP options sit in the header and how they are negotiated.
- Recognize MSS, Window Scale, SACK, Timestamp, TCP Fast Open, and authentication options.
- Distinguish a transparent forwarding middlebox from a TCP proxy terminating two separate connections.
- Predict the impact when a middlebox strips or modifies options during the handshake or mid-session.
- Recognize symptoms such as low throughput, retransmissions, reset connections, or failed handshakes.
- Use Wireshark, `tcpdump`, and socket statistics to compare both sides of a middlebox.
- Choose evidence-based remediations instead of disabling TCP options indiscriminately.

## 1. Where are TCP options located?

The base TCP header is 20 bytes long. The options section can expand the header up to 60 bytes; thus, the options area is at most 40 bytes. The **Data Offset** field in the TCP header indicates header length in 4-byte units, allowing the receiver to find where the payload begins.

Each TCP option has a type code (Kind), length (Length), and option data. Special options such as End of Option List and No-Operation use a single-byte format. Options can be aligned with NOP to match 32-bit boundaries.

~~~text
TCP header
+-------------------------------+
| Source Port | Destination Port|
+-------------------------------+
| Sequence Number               |
+-------------------------------+
| Acknowledgment Number         |
+-------------------------------+
| Data Offset | Flags | Window  |
+-------------------------------+
| Checksum    | Urgent Pointer  |
+-------------------------------+
| TCP Options (0 to 40 bytes)   |
+-------------------------------+
| Payload                       |
+-------------------------------+
~~~

A middlebox that removes or modifies an option must properly update the header length, Data Offset, and TCP checksum. Simply deleting bytes without updating related fields can render the packet malformed and cause it to be dropped by the endpoint or downstream devices.

The options area is capped at 40 bytes. When multiple features are negotiated simultaneously, not all options can fit in every segment. Some options appear only in SYN; others are sent in ACKs or data segments after the handshake completes.

## 2. Common TCP options

| Option | Purpose | Primary time of use |
|---|---|---|
| MSS (Kind 2) | Reports the maximum TCP payload size an endpoint is willing to receive | SYN |
| Window Scale (Kind 3) | Expands the receive window beyond the 16-bit Window field limit | SYN and SYN/ACK for negotiation |
| SACK Permitted (Kind 4) | Indicates capability to support Selective Acknowledgment | SYN |
| SACK (Kind 5) | Reports byte ranges received out of order | ACKs after negotiation |
| Timestamp (Kind 8) | Carries TSval/TSecr, supporting RTT measurement and PAWS | Negotiated in SYN, then used throughout the session |
| TCP Fast Open (Kind 34) | Supports sending early data in SYN when conditions are met | SYN and related replies |
| TCP MD5 Signature (Kind 19) | Authenticates TCP segments in certain deployments | Segments of the protected connection |
| TCP-AO (Kind 29) | Authenticates TCP via the Authentication Option | Segments of the protected connection |

Not all operating systems or devices support every option. Support depends on kernel version, configuration, socket type, and network devices along the path.

### MSS

The MSS an endpoint sends in SYN is the maximum TCP payload size that endpoint is willing to receive from its peer. It is a value for the receive direction of the endpoint advertising the MSS.

MSS is not MTU. MTU measures packet size at the network/link layer; MSS measures only TCP data, excluding IP and TCP headers. When calculating the actual payload that fits within an MTU, include all headers and active TCP options.

### Window Scale

The Window field in the TCP header is 16 bits wide. Window Scale lets that Window value be interpreted using a bit-shift multiplier negotiated in SYN. This is necessary on high-bandwidth, high-RTT links where a 65,535-byte window is insufficient to keep the pipe busy.

Each endpoint advertises the scale factor for the receive window it will send. Both sides must negotiate the option during the handshake for window scaling to work properly.

### SACK

SACK allows the receiver to report byte ranges received out of order, while cumulative ACK still points to the next contiguous expected byte. The sender can retransmit missing ranges rather than resending all data after the cumulative ACK point.

SACK Permitted is exchanged in SYN. Once negotiated, SACK blocks can appear in ACKs.

### Timestamp

TCP Timestamp carries TSval from the sender and TSecr echoing the received timestamp. It supports RTT measurement and PAWS, helping identify stale segments in cases where sequence numbers may wrap around.

Once Timestamps are negotiated, a middlebox stripping the option from mid-session segments can cause endpoints to handle packets unexpectedly. Specific behavior depends on how the endpoint validates timestamps and handles segments missing the option.

### TCP Fast Open

TCP Fast Open (TFO) can allow a client to send data in SYN when it holds an appropriate cookie. A middlebox that rejects data in SYN or does not understand the TFO option can block the feature, forcing the client to fall back to a normal handshake or causing failures if fallback is poorly implemented.

## 3. How can a middlebox handle TCP options?

A middlebox is a device sitting between two endpoints that participates in forwarding or processing traffic. Common types include:

- **Stateful firewall:** tracks connection state, inspects flags, and may enforce policies on options.
- **NAT:** translates addresses/ports and updates checksums; some ALGs also rewrite payloads or sequence numbers.
- **Load balancer:** may forward TCP transparently or terminate the connection and open a new one to a backend.
- **Proxy:** terminates a TCP connection from the client and opens a separate TCP connection to the server.
- **IDS/IPS or DPI appliance:** inspects headers/options, normalizes packets, and blocks anomalous patterns or disallowed options.

Common handling behaviors:

1. **Forward intact:** keep options and related fields exactly as sent by the endpoint.
2. **Strip option:** remove an option, often to avoid issues with legacy gear or per security policy.
3. **Modify value:** e.g., lower MSS in SYN to match a tunnel's MTU.
4. **Normalize header:** reorder or canonicalize option encoding; must preserve lengths and semantics.
5. **Drop packet:** reject SYN or segments containing options unsupported by the device.
6. **Terminate TCP:** a proxy establishes two independent connections and negotiates options separately on each.

A middlebox may alter packets in only one direction. Thus, SYN from client to server and SYN/ACK from server to client can be treated differently.

## 4. Difference between transparent forwarding and a TCP proxy

This distinction is critical when analyzing compatibility.

**A transparent forwarding middlebox** preserves a single logical TCP connection between the two endpoints. If it modifies or strips options, the two endpoints may no longer agree on negotiated features. The device must maintain valid headers and preserve TCP semantics.

**A TCP proxy** terminates the connection on one side and creates another connection on the other side:

~~~text
Client             TCP proxy / Load balancer              Server
  |                         |                                |
  |---- TCP connection A -->|                                |
  |                         |---- TCP connection B --------->|
  |                         |                                |
  |  Options negotiated     |  Options negotiated            |
  |  separately with proxy  |  separately with server        |
~~~

In the proxy model, the client negotiates MSS, Window Scale, SACK, and Timestamps with the proxy. The proxy negotiates a different set of options with the server. The two connections have independent sequence numbers, ACKs, congestion control, and TCP state.

Therefore, captures on opposite sides of a proxy can show different options without indicating a bug. Determine whether a device proxies TCP or merely forwards packets before comparing captures.

## 5. MSS clamping and MTU issues

A legitimate middlebox use case is **MSS clamping**. When TCP traverses a VPN, tunnel, or encapsulation, the usable MTU can be smaller than the outer network's MTU. If an endpoint advertises too large an MSS, packets after adding tunnel headers may exceed the MTU and require fragmentation or get dropped.

A middlebox can lower MSS in SYN to inform the peer that the receiving side wants smaller TCP payloads. It must recompute the TCP checksum properly and handle both directions if needed.

Simple estimation formula:

~~~text
Maximum TCP payload
  <= Path MTU
     - IP header
     - TCP header (including active options)
~~~

For example, a tunnel lowers the usable MTU. If MSS is not adjusted, large packets may be dropped when Path MTU Discovery does not function properly. The result can be a successful handshake followed by stalls or retransmissions during large data transfers.

Clamping MSS too low is also harmful: every byte of payload requires more segments, increasing header overhead, ACK traffic, and CPU processing. Therefore, clamp only to the path's actual MTU and verify both directions.

## 6. When Window Scale is stripped

If a middlebox removes Window Scale in SYN or SYN/ACK, the two endpoints may fail to negotiate the feature. The receive window is then capped by the unscaled 16-bit Window field interpretation.

On high-BDP paths, a small receive window can keep throughput low despite low packet loss and stable RTT. Symptoms may include:

- The handshake completes normally.
- The receiver does not advertise a zero window, yet the maximum window remains small.
- The sender frequently runs out of allowed bytes to send before an ACK returns.
- Throughput is far below what link bandwidth could provide.
- The issue is more pronounced at high RTT or during large file transfers.

Check Window Scale in both SYN and SYN/ACK. Looking at a single packet is insufficient to conclude the option was negotiated in both directions.

Do not assume increasing `SO_RCVBUF` will fix the issue if Window Scale is being stripped on the path. The kernel can allocate a larger buffer, but the peer still cannot interpret an extended receive window if the handshake negotiation failed.

## 7. When SACK is stripped

If SACK Permitted is stripped during the handshake, the endpoints may not use SACK. TCP still functions using cumulative ACKs and retransmissions, but recovery when multiple segments are lost in the same window can be less efficient.

If a middlebox strips SACK blocks after negotiation succeeded, the sender loses visibility into out-of-order received byte ranges. The sender may have to retransmit more data or recover more slowly.

Signs to check:

- Packet loss or duplicate ACKs occur.
- Does the receiver send SACK blocks in a capture near the receiver?
- Does the sender receive those SACK blocks in a capture near the sender?
- Do retransmissions and retransmitted bytes increase after crossing the middlebox?

The absence of SACK does not mean the TCP connection is unreliable; cumulative ACKs and retransmissions still operate. The primary issue is reduced loss recovery efficiency.

## 8. When Timestamp is modified or stripped

Timestamps are negotiated in the handshake. Once enabled, endpoints may rely on TSval/TSecr for RTT measurement and PAWS. If a middlebox removes or alters Timestamps mid-session, possible outcomes include:

- An endpoint drops segments missing Timestamps or carrying timestamps invalid under PAWS state.
- RTT measurement is disrupted.
- Packets are retransmitted even though the physical link did not drop data.
- A connection runs for a while and then fails when stale segments or anomalous timestamps appear.

Do not claim every Timestamp removal causes connection failure. Behavior depends on the endpoints, negotiated timestamp state, and how the middlebox modifies packets. Capture on both sides to see where the option is altered.

## 9. TCP Fast Open and less common options

An older middlebox may assume SYNs never carry payloads or may reject unknown TCP options. This can prevent TFO from working or cause SYNs to be dropped.

Some implementations can fall back to a standard three-way handshake if TFO is unsupported. However, if the middlebox or endpoint handles it inconsistently, clients may experience timeouts, retries, or connection errors.

Authentication options such as TCP MD5 Signature and TCP-AO warrant special attention. They protect segment integrity/authenticity. If a middlebox modifies protected fields, changes options, or adjusts sequence numbers without participating in the authentication mechanism, MAC verification can fail. NATs or proxies must be specifically designed for these protections; you cannot assume a TCP-rewriting device is compatible.

### ECN is not a TCP option

ECN is often mentioned alongside TCP features negotiated in SYN, yet ECN signaling lives in bits of the TCP flags and the IP header's ECN field, not in a separate TCP option. A middlebox that clears ECN flags or strips CE markings on IP packets can break ECN even while leaving all TCP options intact.

When troubleshooting, distinguish TCP options from TCP flags and IP header fields. Do not look for ECN as a Kind/Length/Value option in the TCP options list.

## 10. Symptom and hypothesis table

| Symptom | Option or behavior to check | Possible outcome |
|---|---|---|
| Handshake fails when enabling a new feature | Options in SYN/SYN-ACK, whether packets are dropped | Middlebox rejects option or SYN payload |
| Handshake succeeds but low throughput at high RTT | Window Scale | Receive window is not scaled |
| Large file transfer stalls while small packets work | MSS, PMTUD, required ICMP | Large packets exceed usable MTU or hit a blackhole |
| Poor loss recovery, excessive retransmissions | SACK Permitted/SACK blocks | Selective acknowledgment information is lost |
| Segments dropped after Timestamp was negotiated | Timestamp/PAWS | Option stripped or modified mid-session |
| TFO slow or frequently falls back | TCP Fast Open | SYN option or SYN data is blocked |
| Connections with TCP-AO/MD5 fail across NAT/proxy | Authentication options and header rewrites | MAC becomes invalid after modification |
| Different options on two sides of a device | TCP proxy termination | Two TCP connections negotiate independently |

This table provides hypotheses to test, not automatic conclusions. A symptom may stem from MTU, firewalls, applications, congestion, or link errors unrelated to TCP options.

## 11. Compatibility diagnostic workflow

### Step 1: Identify devices and processing modes

Map the path: client, firewall, NAT, VPN, load balancer, proxy, and server. Determine which devices forward packets and which terminate TCP.

If a proxy is present, treat the two sides as two separate TCP connections. Do not compare sequence numbers or option negotiation as if it were a single end-to-end connection.

### Step 2: Capture on both sides

Collect packet captures near the client and near the server, simultaneously if possible. Use the same test flow and record addresses/ports, start time, device versions, and relevant configurations.

Example on Linux:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-options.pcap 'host 192.0.2.10 and tcp'
~~~

The address `192.0.2.10` belongs to the documentation range; replace it with the test host address in an authorized environment. Choose the appropriate interface and ensure both directions under analysis are captured.

### Step 3: Compare SYN and SYN/ACK

In Wireshark, filter for SYNs:

~~~text
tcp.flags.syn == 1
~~~

Compare each option and value:

- MSS advertised by each endpoint.
- Window Scale in SYN and SYN/ACK.
- SACK Permitted.
- Timestamp and TSval/TSecr values.
- TCP Fast Open if present.
- Authentication options if deployed.

If an option appears in the capture before the middlebox but vanishes after it, you have evidence the device or path altered the packet. If both sides show the option with different values, check for MSS clamping, proxy termination, or rewriting devices.

### Step 4: Track options throughout the session

Do not look only at the handshake. Inspect subsequent ACKs and data segments:

- Do SACK blocks pass through?
- Do Timestamps appear consistently as expected for a negotiated session?
- Are packets showing unexpected changes in Data Offset or checksum?
- Do RSTs or retransmissions begin right after an option disappears?

A device might forward SYN intact while modifying later segments, or vice versa.

### Step 5: Correlate TCP state on endpoints

On Linux:

~~~bash
ss -ti
~~~

Depending on the kernel, this shows RTT, retransmissions, congestion window, and other TCP metrics. On Windows, `Get-NetTCPConnection` and `netstat -s` provide connection state and general TCP statistics.

Correlate anomalies in the capture with application logs, CPU, interface drops, and socket state. This distinguishes option issues from receiver bottlenecks or network congestion.

### Step 6: Controlled testing

Change one variable at a time in a test environment:

1. Compare a direct path against the path through the middlebox if policy allows.
2. Toggle individual TCP features on the test endpoint, changing only one factor per run.
3. Keep workload, data size, and test duration constant.
4. Compare handshake, throughput, RTT, retransmissions, and application errors.
5. Record the middlebox configuration before making changes.

Do not disable TCP options across the board in production just to "make errors go away." That can mask symptoms while degrading performance, security, or recovery resilience.

## 12. Useful Wireshark display filters

The following filters help narrow down packets to inspect:

- `tcp.flags.syn == 1` — SYN and SYN/ACK.
- `tcp.flags.reset == 1` — segments with RST.
- `tcp.analysis.retransmission` — retransmissions identified by Wireshark.
- `tcp.options.mss_val` — MSS value if your Wireshark version supports this field.
- `tcp.options.wscale.shift` — Window Scale shift factor.
- `tcp.options.sack_perm` — SACK Permitted.
- `tcp.options.timestamp.tsval` — TSval.
- `tcp.options.timestamp.tsecr` — TSecr.

Exact field names may vary across Wireshark versions. If a filter is not recognized, expand TCP Options in Packet Details or use autocomplete to find supported field names.

When comparing two captures, watch out for checksum offload: captures taken on a sending host may show an incomplete TCP checksum because the NIC computes it afterward. A "bad" checksum in a sender-side capture does not by itself prove a middlebox corrupted the packet.

## 13. Remediation by root cause

### Middlebox strips options unnecessarily

- Review firewall/DPI policies and firmware.
- Configure the device to allow needed options if security policy permits.
- If the device lacks support, upgrade or replace it with one that handles options properly.
- Verify the change using captures on both sides.

### MSS mismatches MTU

- Determine usable MTU on every path segment, including VPNs/tunnels.
- Check Path MTU Discovery and whether required ICMP messages are being blocked.
- Clamp MSS only to the actual MTU.
- Re-measure both large and small data transfers in both directions.

### Window Scale or SACK fails to operate

- Verify whether the option was negotiated in SYN/SYN-ACK.
- Identify which device strips the option or SACK blocks.
- Evaluate throughput at high RTT and recovery behavior after packet loss.
- Restore the option if the middlebox can forward it safely.

### Timestamp or authentication option interference

- Check whether a device strips/modifies options mid-session.
- For TCP-AO/MD5, design the path so intermediate devices do not invalidate authentication, or use a proxy integrated per the security architecture.
- Do not disable authentication solely to make a connection work without evaluating security requirements.

### Proxy terminating TCP

- Confirm this is intended behavior of the load balancer/proxy.
- Measure and inspect the client-facing and server-facing connections separately.
- Check timeouts, buffers, MSS, Window Scale, and congestion control on each leg.
- Do not require both legs to share identical TCP options when the proxy intentionally negotiates them independently.

## 14. Common misconceptions

- **"TCP options appear only in SYN."** False. Many options are negotiated in SYN and continue appearing in subsequent segments; SACK blocks typically appear in ACKs.
- **"MSS is the same as MTU."** False. MSS is the maximum TCP payload size an endpoint is willing to receive; MTU measures packet size at the network/link layer.
- **"Only one side needs to send Window Scale."** False. Both sides must exchange the option in the handshake for window scaling to be used properly.
- **"Without SACK, TCP is unreliable."** False. Cumulative ACKs and retransmissions still operate; packet loss recovery efficiency may decrease.
- **"All firewalls strip TCP options."** False. Behavior depends on the device, firmware, and policy.
- **"A proxy changing options means packets are corrupted."** False. A proxy terminates two separate TCP connections, so each leg can negotiate different options.
- **"A bad checksum packet in a capture proves the middlebox mangled it."** False. Checksum offload can cause host-side captures to display uncomputed checksums.
- **"ECN is a TCP option."** False. ECN uses bits in TCP flags and the IP header's ECN field.
- **"Disabling all options is a safe fix."** False. It can degrade throughput, recovery, and authentication protection; isolate the specific option causing trouble.

## 15. Self-check

**Question 1:** Must a TCP proxy forward MSS and Window Scale unchanged from the client to the server?

**Answer:** No. A proxy terminates the client connection and opens a separate connection to the server. Each leg can negotiate MSS, Window Scale, and other options independently.

**Question 2:** Why can stripping Window Scale cause low throughput on high-RTT paths?

**Answer:** If Window Scale is not negotiated, the receive window is constrained by the unscaled 16-bit Window field. That window may be far smaller than the BDP and fail to keep enough data in flight.

**Question 3:** What problem is MSS clamping typically used to solve?

**Answer:** It reduces the advertised MSS in SYN so TCP payloads fit within the usable MTU, especially when traffic traverses a VPN or tunnel with extra overhead.

**Question 4:** If SACK Permitted is present in SYN but SACK blocks never reach the sender, what should you check?

**Answer:** Compare captures on both sides of the middlebox to pinpoint where SACK blocks are dropped; also inspect retransmissions and loss recovery.

**Question 5:** Why can stripping Timestamps mid-session cause issues even though the handshake succeeded?

**Answer:** Both endpoints may have negotiated using Timestamps on post-handshake segments. Disappearing or altered options can affect timestamp checks, PAWS, or RTT measurement depending on the implementation.

**Question 6:** How do you distinguish an option modified by a middlebox from two TCP legs independently negotiated by a proxy?

**Answer:** Determine whether the proxy terminates TCP, then capture both sides. A proxy produces two separate handshakes and two connection states; a transparent forwarding middlebox maintains a single end-to-end logical connection.

## Key takeaways

TCP options are negotiated and used according to their own rules; middleboxes may forward, modify, strip, or terminate TCP via a proxy. MSS clamping can help adapt to MTU, whereas stripping Window Scale, SACK, or Timestamps can degrade performance or cause errors. A proxy has two TCP legs, so each side is allowed to negotiate differently. When troubleshooting, capture before and after the device, compare SYN/SYN-ACK and in-session segments, determine whether the device acts as a proxy, and adjust only options supported by evidence.
