# Timed UDP Mappings Despite a Connectionless Protocol

UDP does not establish a connection like TCP. Each datagram is sent independently and the UDP header contains no handshake, connection state, or session-close notification. Even so, NAT and stateful firewalls usually create a temporary **mapping** or **pinhole** when they see UDP traffic pass through. The device keeps this information to translate addresses/ports and decide whether return datagrams are permitted inbound.

UDP mappings are typically held for an inactivity period. When the timer expires, the device deletes the state. Datagrams sent from outside afterward may no longer find a mapping to forward to the internal socket, even though the internal application is still running and the UDP socket remains open. This is why real-time apps, games, voice/video, and NAT traversal protocols often need keepalives or mapping discovery and recovery mechanisms.

After this lesson, you will be able to:

- Explain why NAT keeps state for UDP even though UDP is connectionless.
- Distinguish NAT mapping from firewall filtering state.
- Describe how mappings are created, refreshed, and expired.
- Distinguish NAT timeouts from application timeouts.
- Design UDP keepalives with appropriate intervals, jitter, and resource limits.
- Recognize endpoint changes when mappings expire or networks switch.
- Explain the role of STUN/ICE in discovering and maintaining paths through NAT.
- Diagnose mapping expiry using packet captures, conntrack, and application logs.

## 1. UDP is connectionless, yet NAT still needs state

UDP provides only a datagram service. A single UDP socket can send datagrams to multiple peers and receive datagrams from multiple peers without a TCP-style handshake. The UDP header has no SYN, FIN, sequence number, or connection ID.

IPv4 NAT/PAT needs to remember address and port translations. When an internal host sends a datagram, NAT can create state to replace the private source address/port with a public address/port. When a matching return datagram arrives, NAT looks up the mapping and forwards the packet to the internal host.

For example, internal host `10.0.0.25:53000` sends UDP to server `198.51.100.40:9000`. NAT has public address `203.0.113.7` and selects external port `41000`:

```text
Internal host                NAT/PAT                       Server
10.0.0.25:53000  -- UDP -->  203.0.113.7:41000  -- UDP -->  198.51.100.40:9000
       |                         |
       |                         +-- store temporary mapping
       |                             10.0.0.25:53000
       |                             <-> 203.0.113.7:41000
       |                                  (and may bind to remote endpoint)
       |                         |
       |<-- UDP response --------+<-------------------------|
```

Addresses and ports in the example are illustrative only. NAT may pick a different external port, preserve the port if possible, or use a mapping algorithm dependent on the remote endpoint.

This mapping is middlebox state, not a UDP connection established by the UDP protocol. The application may still keep its socket open while NAT has already deleted the mapping.

## 2. Mapping and filtering are two distinct concepts

NAT mapping answers the question: which internal address/port is translated to which external address/port? Filtering answers the question: packets from which remote endpoints are allowed to pass through that mapping?

The two mechanisms can have separate behaviors and timers:

| Component | Function | Expiration Can Cause |
|---|---|---|
| NAT mapping | Translates address/port tuples between two sides | NAT no longer knows which internal socket to forward external packets to |
| Filtering/pinhole state | Governs which remote endpoints are allowed to send inbound | Mapping may still exist, yet packets from the peer are not permitted |
| Firewall conntrack state | Tracks traffic to apply rules/stateful inspection | Firewall may drop packets even though NAT translation remains |
| UDP socket state in application | Local socket bind and process buffers | Application can no longer receive or process datagrams |

Therefore, seeing a mapping in the NAT table does not guarantee any peer can send inbound. Conversely, the application seeing the socket still bound to a port does not prove external NAT/firewalls still retain state.

## 3. When is a mapping created?

In a typical NAT model, the first datagram going from the internal network outward creates a dynamic mapping. NAT records the internal source address/port and the address/port used on the external side. Return packets can then be looked up via the state table.

Dynamic mappings are usually created or refreshed when there is an outbound packet from the internal socket. Some NATs have static mappings or port-forwarding configurations, where mappings exist by configuration rather than solely by recent traffic.

General steps:

1. Application binds a UDP socket to a local address/port.
2. Application sends a datagram to a remote endpoint.
3. NAT creates or finds a mapping for the matching tuple.
4. NAT replaces the source address/port and forwards the datagram outward.
5. Remote server replies with a datagram to the public address/port.
6. NAT checks the mapping and filtering state, then forwards the packet to the internal socket if valid.
7. When inactive for a configured duration, the timer can expire and the mapping is deleted.

Not every device uses the same mapping type. Behavior depends on the NAT implementation, firewall, home router, carrier CGNAT, and enterprise network policy.

## 4. How do mappings depend on endpoints?

NAT can create mappings with varying degrees of dependence on the remote endpoint. This affects whether a keepalive sent to server A maintains a mapping used for peer B.

| Mapping Type | How It Maps | Practical Consequence |
|---|---|---|
| Endpoint-independent mapping | Same internal IP:port typically uses the same external IP:port for multiple remote endpoints | One mapping can be used with multiple peers, depending on filtering policy |
| Address-dependent mapping | Mapping depends on the remote IP address | Sending to a different IP may create a different mapping |
| Address-and-port-dependent mapping | Mapping depends on both remote IP and port | Sending a keepalive to another endpoint may not refresh the mapping for the needed endpoint |

These are NAT behavior classifications used to describe mappings. You cannot conclude the NAT type simply from one successful UDP send; you must test behavior with multiple remote endpoints or use NAT traversal tools.

For example, an application is exchanging UDP with peer B but only sends keepalives to server A. If the NAT uses endpoint-dependent mapping, packets to A may refresh A's mapping while the mapping for B still expires. Keepalive design must account for the peer and actual NAT behavior.

## 5. Why do UDP mappings expire?

NAT and firewalls have finite memory. If they kept all UDP mappings forever, devices would accumulate excessive state from sockets that are no longer active. Timers help free unused entries.

Mappings usually have an idle timer. When the device observes matching activity, the timer can be refreshed. When no packets arrive within the timeout period, the entry is removed.

When a mapping expires:

- NAT can release the allocated public port.
- A new packet from inside may create a new mapping.
- The new mapping may reuse the old port or be assigned a different external port.
- Datagrams from a remote peer to the old mapping may be dropped because there is no longer an entry to translate.
- The firewall may have its own filtering/conntrack timeout, so an existing NAT mapping still does not guarantee packets are allowed through.

Mapping expiration does not close the internal socket, send a FIN, or notify the application. The application only detects it indirectly through missing datagrams, protocol timeouts, or new endpoint information upon re-exchanging traffic.

## 6. Do UDP timers have a fixed value?

There is no single expiration duration applicable to all NATs. Timers depend on device type, configuration, firmware, carrier, load, traffic type, and firewall policy. Cellular networks, public Wi-Fi, home routers, and CGNAT can behave differently.

RFC 4787 provides guidance for UDP NAT: the default UDP mapping timer should not be shorter than 2 minutes, and 5 minutes or more is recommended; devices may apply shorter timeouts for certain specific ports by policy. This is design guidance for NATs, not a guarantee that every router/CGNAT in use holds mappings that long.

Do not hard-code assumptions such as "UDP mappings always last 2 minutes" or "every NAT deletes mappings after 30 seconds." Measure on target network paths, choose a keepalive interval with a safety margin, and be prepared to handle mapping changes.

## 7. Which packets refresh the timer?

Typically, outbound packets from the internal host are the most reliable way to refresh a dynamic mapping because they traverse NAT from the exact socket and remote endpoint in use. However, timer refresh details can differ across devices and between mapping and filtering states.

Do not assume any inbound datagram will refresh the mapping. Some devices may update partial state upon receiving a matching packet; others only refresh mappings when seeing outbound packets or follow separate rules. Firewall conntrack may also have separate timeouts and refresh rules.

When designing applications:

- Send keepalives from the exact socket/port you need to maintain.
- If the NAT mapping depends on the remote endpoint, send to the endpoint associated with the mapping you want to keep.
- Do not rely on one-way traffic from the server to guarantee the mapping stays alive.
- If two-way confirmation is needed, use application-layer request/response instead of just one-way packets.
- Re-check the mapping after network changes, socket recreation, or device switches from Wi-Fi to mobile data.

## 8. What is a UDP keepalive?

A keepalive is a small datagram sent periodically to generate activity so middleboxes continue retaining mapping or filtering state. The payload can be an empty message if the protocol allows, a dedicated heartbeat, or a message belonging to the active protocol.

Keepalives need a format understood by the peer or accepted by middleboxes. Not every NAT requires a specific payload; what usually matters is that the packet traverses the mapping in the right direction with the right tuple. However, an application firewall may filter by content or policy, so empty packets are not always suitable.

A keepalive is not synonymous with:

- A UDP ACK.
- A guarantee that the next packet will arrive.
- Confirmation that the peer application is still alive.
- A guarantee that the NAT mapping will never expire.
- A guarantee that the public IP/port will not change on network transitions.

If the application needs to know whether the peer is still alive, a bidirectional heartbeat and application-layer timeout are required. If only maintaining the mapping is needed, a periodic outbound datagram may suffice on many networks, though missing responses or mapping changes still must be handled.

## 9. Choosing a keepalive interval

The keepalive interval needs to be shorter than the expected idle timeout by a safety margin. Because actual timers may be unknown ahead of time, measure timeouts on target networks and pick a conservative value. Jitter can be added so multiple clients do not send simultaneously at the exact same instant.

For example, if testing on one network type shows mappings usually expire after about 60 seconds, an application might start testing a 20-second interval and measure again. This is only an example of building a safety margin, not a fixed recommendation for every NAT.

Factors to balance:

- **Idle timeout:** the mapping could be deleted before the next keepalive.
- **Packet overhead:** intervals that are too short increase packet rate and processing cost.
- **Battery:** on mobile devices, waking the radio frequently increases power consumption.
- **Data usage:** small keepalives sent to many servers/peers can add up to significant traffic.
- **Server load:** millions of clients sending heartbeats too frequently create heavy server load.
- **Timer jitter:** OS schedulers may delay tasks, especially when the app is backgrounded.
- **Network transitions:** IP, interface, or NAT changes can invalidate the old mapping even if a keepalive was just sent.

Choose the interval according to your latency/reliability budget and platform policies. Mobile apps may need longer intervals or appropriate push/relay mechanisms rather than maintaining continuous UDP mappings when real-time interaction is unnecessary.

## 10. Python example for periodic keepalives

The following example sends a small heartbeat to a UDP server from the same bound socket. It uses a monotonic clock for scheduling and adds small random jitter to avoid synchronizing many clients.

```python
import random
import socket
import time

SERVER = ("198.51.100.40", 9000)
INTERVAL_SECONDS = 20.0  # lab example; measure for actual NAT
JITTER_SECONDS = 2.0

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 0))  # let OS pick local ephemeral port

try:
    next_send = time.monotonic()
    while service_is_running():
        now = time.monotonic()
        if now < next_send:
            time.sleep(next_send - now)

        payload = b"APP_KEEPALIVE_V1"
        try:
            sock.sendto(payload, SERVER)
        except OSError as exc:
            record_keepalive_send_error(exc)

        interval = INTERVAL_SECONDS + random.uniform(
            -JITTER_SECONDS, JITTER_SECONDS
        )
        next_send = time.monotonic() + interval
finally:
    sock.close()
```

`service_is_running()` and `record_keepalive_send_error()` are placeholders. The example only illustrates send scheduling; it does not receive replies, verify peer liveness, or know whether NAT successfully kept the mapping. If two-way verification is required, add responses with a request ID/nonce and a deadline.

In production, avoid `time.sleep()` on a thread handling multiple sockets. Use an appropriate scheduler/event loop, cap retries, and record metrics. When a socket or network interface is recreated, check whether the local port remains the same.

## 11. Bidirectional heartbeats and detecting peer loss

If the application needs to know whether a peer is still active, use request/response messages:

1. Client sends a heartbeat containing a sequence or nonce.
2. Server returns a response containing the same ID.
3. Client records RTT if the response arrives before the deadline.
4. If no response arrives, client marks a suspect state and retries with backoff.
5. After a failure threshold, the application transitions the session to disconnected/reconnecting.

A single timeout does not prove the peer has shut down. Request or response datagrams can be lost, delayed, or filtered. Multiple failures, backoff, and an overall deadline are needed to avoid false positives.

Bidirectional heartbeats both generate outbound client traffic and check the return path, at a higher cost than one-way keepalives. Separate the two goals in your design: preserving mappings and checking liveness. Some systems only need the first goal; control systems or real-time sessions usually need both.

## 12. NAT rebinding and endpoint changes

When a mapping expires and is recreated, NAT may assign the same external port or a different port. When a device switches from Wi-Fi to cellular, changes IP address, switches routers, or moves behind a different CGNAT, the public endpoint can change completely.

A peer observing a new source address/port is commonly called **NAT rebinding** or endpoint rebinding. Applications should not assume a previously discovered public IP/port persists for the entire session.

Consequences:

- A peer may keep sending to the old endpoint and receive no response.
- The server may see new datagrams arriving from a different source port.
- Old firewall/filtering state may no longer apply.
- Session logic must identify clients by session ID or credentials, not solely by IP/port.
- The application must verify the new endpoint before shifting the data flow to it.

Do not automatically trust every datagram from a new source port as the same client. Use authentication, nonce/challenge, or secure session mechanisms to prevent spoofing and hijacking.

## 13. STUN, ICE, and keepalives in NAT traversal

STUN enables an endpoint to discover the address/port observed by a server from the outside. The result indicates the mapping at query time along the path to that STUN server; it does not guarantee every other peer will observe the same mapping if the NAT uses endpoint-dependent mapping.

ICE uses candidate gathering and connectivity checks to find a path between peers, typically combining host, server-reflexive, and relay candidates. Connectivity checks/consent freshness can generate periodic traffic that helps maintain needed state, though exact intervals and semantics belong to the specific ICE protocol.

TURN relays forward datagrams through an intermediate server when direct connectivity is not feasible. Relays lengthen the path and latency, yet are often more stable across restrictive NAT/firewalls.

Do not confuse:

- **STUN:** discovers mappings/server-observed addresses and assists NAT traversal.
- **ICE:** selects paths by testing connectivity across candidates.
- **TURN:** relays traffic when direct paths do not succeed.
- **Application keepalive:** application-defined messages to maintain mappings or check liveness.

A single successful STUN response does not prove a mapping will last forever. ICE/relay setups also need to handle network changes, consent failures, and session restarts according to the protocol.

## 14. When are keepalives not a good solution?

Keepalives have costs and maintaining mappings is not always desirable:

- Background mobile apps may be suspended by the OS, preventing timers from firing on schedule.
- NAT or firewalls may clear state by other policies despite small packets.
- Endpoint-dependent mappings require packets sent to the exact remote tuple.
- CGNAT or enterprise networks may enforce policies outside the application's control.
- Overly frequent keepalives increase battery drain, data usage, and server load.
- If the peer is already offline, one-way keepalives only generate traffic without restoring the session.

If the application does not need to receive unsolicited traffic while idle, it can accept mapping expiration and recreate it when the user becomes active. If continuous real-time communication is needed, consider ICE/TURN or transports/services designed for NAT traversal rather than guessing NAT timers.

## 15. Diagnosing mapping expiry

To determine whether a mapping expired or packets were lost elsewhere, observe both inside and outside NAT if possible.

Procedure:

1. Record the local IP/port and remote IP/port the application is using.
2. Capture outbound datagrams on the LAN side and record the public source IP/port on the WAN side or at the server.
3. Send a packet, then leave it idle for increasing intervals.
4. After each interval, send a new datagram from the same socket and check whether the mapping persisted or changed.
5. Send a response from the server to the observed public endpoint; confirm whether the packet reaches the LAN.
6. Repeat with keepalives at different intervals.
7. Compare mapping timers, firewall filtering, and application timeouts.
8. Test on Wi-Fi, mobile data, VPN, or CGNAT if those are deployment environments.

Do not conclude a mapping expired just because no response arrived. The server, routing, firewall, packet loss, or peer application could also be the cause. Verify that the outbound datagram left the host, the server received it, and the response was sent.

## 16. Linux tools and packet capture

### 16.1. Inspecting conntrack

On Linux using Netfilter conntrack, you can inspect UDP entries with:

```bash
sudo conntrack -L -p udp
```

Monitor conntrack events during mapping creation, refresh, and expiration wait:

```bash
sudo conntrack -E -p udp
```

Entries typically display the original tuple and reply tuple. Exact formatting depends on conntrack/kernel version. If the `conntrack` command is missing, you may need to install `conntrack-tools` following system administration procedures.

### 16.2. Reading configured timeouts

Some Linux kernels expose UDP conntrack timeouts via sysctl:

```bash
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

Parameter names and availability depend on the kernel/modules. This is the conntrack configuration of the Linux host being inspected, not necessarily the timer of an external router/NAT. Do not change system timeouts just to fix a single application before understanding the impact on the entire host.

### 16.3. Capturing packets with tcpdump

```bash
# Capture UDP on internal host
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-lan.pcap

# Capture on WAN interface of NAT if permitted
sudo tcpdump -nn -i eth0 'udp port 9000' -s 0 -w udp-wan.pcap
```

Replace `eth0` with the actual WAN interface. Compare the source port before and after NAT to observe translation. If you only have a LAN capture, use server logs on the outside to identify the public tuple.

## 17. Analyzing with Wireshark

Basic display filters:

```text
udp.port == 9000
udp.srcport == 41000
udp.dstport == 9000
```

Observe:

- Whether inside and outside source ports change.
- Whether, after an idle period, an outbound packet creating a new mapping uses a different external port.
- Whether the server sends responses to the old or new public endpoint.
- Whether responses appear on WAN without appearing on LAN.
- Whether there are related ICMP errors or firewall drop events.
- Timestamps of the last packet before idle and the first packet after idle.

Wireshark only shows packets at the capture point. If a capture inside NAT does not show inbound packets, you cannot conclude NAT dropped them without knowing whether the packets reached the WAN interface. Capturing on both sides and inspecting conntrack logs help narrow it down accurately.

## 18. Symptoms and troubleshooting table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| UDP works initially, stops after an idle period | NAT mapping or firewall state expired | Measure idle interval, check conntrack and dual-side captures |
| Sending outbound again restores traffic | Outbound packet created/refreshed the mapping | Compare public tuple before and after idle |
| Keepalive sent to server A, yet peer B still cannot reach | Endpoint-dependent mapping or filtering | Check mapping's remote tuple and send keepalive to the right peer |
| Public source port changes after idle | Old mapping expired and NAT assigned a new mapping | Update endpoint via STUN/ICE or protocol signaling |
| Mapping remains, yet inbound packets are dropped | Filtering state or firewall policy expired | Inspect filtering/conntrack and remote endpoint |
| App times out even though packets reached host | Wrong socket bind, full receive queue, or slow app processing | Check `ss`, UDP counters, and receive-loop logs |
| Fails only on mobile data or CGNAT | Different timers/policies or network transitions | Measure per network separately, check endpoint rebinding |
| Keepalive increases battery drain or server load | Interval too short or large client count | Measure cost, safely raise interval, or use suitable relay/push |

## 19. Keepalive design checklist

1. **Define the goal:** only keeping the NAT mapping alive or also checking peer liveness?
2. **Identify the tuple:** socket local port, remote IP/port, and mapping/filtering types that may apply.
3. **Measure idle timeouts:** test on target networks instead of assuming a single value.
4. **Pick an interval with margin:** shorter than the observed timeout and accounting for scheduler jitter.
5. **Add jitter:** prevent large numbers of clients from sending at once.
6. **Cap resources:** calculate aggregate packet rate, server load, battery, and data usage.
7. **Handle errors:** retry with backoff, deadlines, and attempt limits.
8. **Detect rebinding:** do not assume the public IP/port stays fixed.
9. **Authenticate new endpoints:** use session credentials, challenges, or secure mechanisms.
10. **Have a fallback:** signaling, ICE/TURN, or session recreation when mappings cannot be maintained.

## 20. Common misconceptions

- **"UDP is connectionless so NAT keeps no state."** NAT needs mappings to translate addresses/ports and usually keeps temporary entries.
- **"The UDP socket is still open, meaning the mapping still exists."** The socket belongs to the host; the mapping belongs to NAT/firewall and has its own timer.
- **"NAT mapping and firewall filtering are the same thing."** Mapping translates tuples; filtering decides which remote endpoints are allowed in.
- **"All NATs have the same UDP timeout."** Timers depend on device, configuration, network, and policy.
- **"Any inbound packet always refreshes the mapping."** Refresh behavior varies; outbound packets from the exact socket/tuple are the more common active method.
- **"Keepalive is a UDP ACK."** Keepalives do not confirm delivery or that the peer processed data.
- **"Keepalive to one server keeps all mappings alive."** Endpoint-dependent mappings may need traffic to the exact remote endpoint.
- **"Once STUN finds a public port, that port stays fixed."** Mappings can expire or change when peers, NAT, or network paths change.
- **"Application timeout is NAT timeout."** The two timers belong to different layers and can expire independently.
- **"Not seeing packets on LAN proves NAT dropped them."** Packets may not have reached WAN or were dropped by another device; capture at multiple points.

## 21. Key takeaways

UDP has no connection state at transport, yet NAT/firewalls usually create temporary mapping and filtering state when they see datagrams. Mappings have idle timers; upon expiration, return packets can no longer be forwarded to the internal socket even while the socket remains open. RFC 4787 recommends a default UDP mapping timer of at least 2 minutes and recommends 5 minutes or more, though actual timers on routers, firewalls, and CGNAT can differ.

Outbound keepalives from the exact socket and remote tuple can refresh mappings; do not assume inbound traffic or packets sent to a different server will sustain all mappings. Choose an interval with a safety margin and jitter, and account for battery, data usage, and server load. Keepalives are not ACKs and do not prove the peer is alive. When mappings expire or endpoint rebinding occurs, applications must discover the new public IP/port, authenticate the endpoint, and recover the session. Use conntrack, dual-side packet captures, and application logs to distinguish mapping expiry from packet loss, filtering, or host processing issues.
