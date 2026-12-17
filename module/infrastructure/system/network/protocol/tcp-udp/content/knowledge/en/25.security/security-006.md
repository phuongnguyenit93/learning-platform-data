# UDP Floods, Reflection, and Traffic Amplification

UDP is a datagram protocol that does not establish a handshake and does not authenticate source addresses on its own. While useful for DNS, real-time voice, telemetry, and many other services, this property also makes UDP common in Distributed Denial of Service (DDoS) attacks. Attackers can send high volumes of datagrams directly to a victim, or spoof the source address so third parties send responses to the victim. The second pattern is called **UDP reflection**; if the response is larger than the initial request, it also creates **amplification**.

To defend effectively, distinguish three problems: excessive incoming volume saturating the link, high packet rates overwhelming packet-processing devices, and large flow counts exhausting state/conntrack resources. A rate limit on the server can protect the application, yet cannot rescue a link already saturated before traffic reaches the host. Effective defense typically combines hardening UDP services, source spoofing filtering, monitoring, and coordination with ISPs or DDoS mitigation providers.

## 1. UDP and Its Risk Surface

UDP sends independent datagrams. There is no TCP three-way handshake, no transport ACKs, and no automatic retransmission. The UDP header contains source port, destination port, length, and checksum; UDP itself does not prove the source IP address in the packet truly belongs to the sender.

If a network permits packets with spoofed source IPs to exit toward the Internet, a sender can cause UDP responses to be directed to another address. This is the foundation of reflection. A public UDP service can become a reflector if it accepts requests from any source and sends replies to the packet's source address.

UDP is not insecure by default. Risk depends on how the service is deployed, whether source address spoofing is possible on sending networks, firewall/NAT configuration, and traffic controls at intermediate hops.

## 2. Direct UDP Floods

In a direct UDP flood, the target system receives a huge number of UDP datagrams. Traffic may originate from one source, many source addresses, or a set of compromised devices. The goal is to consume bandwidth, packet-processing capacity, CPU, socket receive queues, or stateful middlebox resources.

```mermaid
flowchart LR
    A[Many sources sending UDP datagrams] --> B[Link / Router]
    B --> C[Firewall / Load balancer]
    C --> D[Target server]
    D --> E[UDP application]
    B -. overload .-> F[Packet loss and latency rise]
    C -. overload .-> G[Conntrack / CPU / queue exhausted]
```

A flood can impact multiple layers:

- **Link saturation:** Total bit/s exceeds uplink bandwidth; legitimate traffic is delayed or dropped before reaching the firewall/server.
- **Packet-rate exhaustion:** High packet/s forces routers, firewalls, or kernels to spend excessive CPU on header processing and lookups even before bit/s hits maximum.
- **State exhaustion:** Stateful devices must allocate or look up too many UDP conntrack entries, exhausting tables or memory.
- **Socket/application overload:** Receive queues fill, workers fall behind, and parsers and logging become overloaded.

Bit rate and packet rate are two distinct metrics. Small packets can generate very high packet/s with lower total bandwidth than a stream of large packets. Therefore, monitoring Mbps/Gbps alone is insufficient.

## 3. What Is UDP Reflection?

Reflection occurs when a sender spoofs the source IP as the victim's address and sends UDP requests to a third-party service. The service replies to the source address it observes, which is the victim's spoofed address.

```mermaid
sequenceDiagram
    participant A as Spoofing sender
    participant R as UDP reflector service
    participant V as Victim
    A->>R: UDP request with spoofed source IP = V
    Note over R: Reflector sees V as source address
    R-->>V: UDP response sent to V
```

The reflector does not necessarily know it is participating in an attack. It handles the request like a normal client and sends the reply to the packet's source address. If source address validation on the sending network is properly deployed, spoofed packets can be dropped before leaving the sender's network.

Reflection does not equal amplification. Reflection only describes using a third party to send responses to a target. If the response is similar in size or smaller than the request, it is still reflection without volume amplification.

## 4. Amplification: Why Responses Can Exceed Requests

Some UDP protocols return responses containing far more data than the request. When a reflector returns a much larger response than the request, a small volume of requests can generate much larger traffic directed at a victim.

The volume amplification ratio can be expressed generally as:

\[
\text{Amplification ratio} = \frac{\text{Response bytes}}{\text{Request bytes}}
\]

This ratio describes size asymmetry, not the full measure of attack severity. Total traffic also depends on request counts, reflector counts, packet rates, network overhead, and filtering capacity.

Certain UDP services have historically been abused as reflectors when exposed to the Internet with overly permissive configurations, such as open DNS resolvers, time-synchronization services, discovery services, or unrestricted cache/management services. Specific risk depends on service version, configuration, and response behavior. Do not treat every public DNS/NTP/UDP server as a reflector; what matters is checking whether it responds to unauthorized sources and can generate disproportionate traffic.

## 5. How Reflection and Amplification Differ

| Characteristic | Direct UDP Flood | UDP Reflection | UDP Amplification |
| --- | --- | --- | --- |
| Traffic source reaching target | Senders/bots transmit directly | Third-party services send replies | Reflectors send responses larger than requests |
| Spoofed source IP | May or may not be used | Typically central to classic reflection | Typically used to steer replies toward the victim |
| Third-party involvement | Not required | Yes | Yes |
| Overload target | Bandwidth, packet processing, state, or app | Same, via reflected traffic | Amplifies traffic volume aimed at victim |
| Key defense points | Filtering/rate-limiting and DDoS mitigation | Prevent source spoofing, harden reflectors | Both source validation and curbing disproportionate replies |

In practice, a DDoS campaign can combine multiple traffic patterns. Classification helps select appropriate mitigations, yet should not delay mitigation while waiting to pinpoint exact techniques.

## 6. Why Can Source IP Spoofing Happen?

The source IP address in a packet header is not cryptographic proof of sender identity. Routers typically forward based on the destination address; if the originating network does not filter packets with invalid source addresses, spoofed packets can escape.

**Ingress filtering** and **egress filtering** verify source addresses at network boundaries:

- Ingress filtering checks whether traffic entering a network from outside has a plausible source address for the receiving direction.
- Egress filtering checks whether outbound traffic bears source addresses belonging to ranges that the network is authorized to use.
- BCP 38 and BCP 84 describe source address validation practices to reduce address spoofing.

Source filtering must be designed around multi-homing and asymmetric routing. An overly strict rule misapplied can drop legitimate traffic; the goal is preventing prefixes that cannot originate from a given interface/customer while allowing valid paths.

## 7. Signs of UDP Floods and Reflection

No single metric proves a DDoS attack. Compare against normal baselines and correlate bit rate, packet rate, flow cardinality, source/destination distributions, ports, and application responses.

| Indicator | May Indicate | Needs Verification |
| --- | --- | --- |
| Sharp UDP bit/s spike | Volumetric flood or unusual legitimate load | Interface, destination IP/port, historical baseline |
| Packet/s surges with small payloads | Packet-processing pressure | PPS per interface/protocol, CPU softirq, firewall CPU |
| Many UDP replies from unrelated services | Possible reflection | Source port/service patterns, flow logs, and payload protocol if inspectable |
| Many packets sharing a destination from distributed sources | Distributed flood or reflector pool | ASN/region, source diversity, ingress interface, and legitimacy |
| Conntrack count climbs rapidly | State exhaustion or flow churn | TCP/UDP state, timeouts, insert failures, and table occupancy |
| Server sees less traffic than upstream reports | Uplink or upstream device may be dropping | ISP NetFlow/IPFIX, router counters, and multi-point captures |
| Legitimate clients time out while uplink is full | Congestion from attack traffic or large burst | Loss, latency, queue drops, and per-destination traffic |

Reflection can cause a victim to receive responses without matching requests in application logs. However, the application might not log requests at that layer, or captures might start after traffic loss points. Cross-check flow telemetry and edge captures before concluding.

## 8. Distinguishing Bandwidth, PPS, Conntrack, and Application Limits

A diagnostic workflow must locate the exact exhausting resource:

| Layer | Metrics to Monitor | Typical Impact |
| --- | --- | --- |
| Uplink/interface | bit/s, packet/s, drops, errors | Link saturation, packet loss before server |
| Router/firewall | CPU, PPS, queue drops, ACL counters | Slow packet forwarding or filtering |
| Conntrack/NAT | current/max entries, insert failures, drops | New flows time out or get dropped |
| Kernel/socket | UDP receive errors, buffer drops, socket queue | Datagrams reach host, app cannot read fast enough |
| Application | request rate, worker queue, latency, error rate | Slow responses or rejected requests |

On Linux, defensive indicators can be observed via:

```bash
# Socket and UDP overview
ss -s
ss -u -a -n

# Protocol/kernel statistics
nstat -az | grep -E 'Udp|IpInDiscards|IpInReceives'

# Interface, packet, and drop stats
ip -s link

# Conntrack occupancy if netfilter conntrack is in use
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Counter names and granularity depend on kernel, driver, and configuration. Sample over time to observe growth rates and when errors start; a single snapshot can miss brief bursts.

## 9. Packet Capture and Flow Telemetry

Packet captures help identify protocols, addresses, ports, sizes, and traffic cadence at the capture point. Yet once the uplink is saturated, server-side captures may see only the subset of traffic that still reaches the host. Data from edge routers, ISPs, or scrubbing services is more valuable then.

Useful Wireshark filters for UDP investigations:

```text
# UDP traffic
udp

# UDP to a specific service
udp.dstport == 9000

# Specific destination address
ip.dst == 198.51.100.20
```

Scope captures tightly and protect sensitive data. Avoid capturing broader payloads than necessary; prefer flow metadata whenever possible.

At high volumes, **NetFlow**, **IPFIX**, or **sFlow** help aggregate flows/traffic without storing full packets. Fields to monitor include protocol, source/destination IP, source/destination port, bytes, packets, start/end time, ingress/egress interface, and sampling rate. Always note sampling rates since estimates from sampled flows are not exact packet counts.

## 10. Defense at the Originating Network: Preventing Source Spoofing

The broadest mitigation against reflection is curbing the ability to send packets with spoofed source IPs:

- Deploy source address validation at customer/ISP network boundaries.
- Apply ingress/egress filtering aligned with permitted prefixes on each interface.
- Use strict or loose uRPF where suited to topology; in asymmetric/multi-homed networks, evaluate carefully before enabling strict mode.
- Verify anti-spoofing on cloud networks, VPNs, container overlays, and peering points.
- Monitor packets dropped by source validation to catch misconfigured rules.

A victim server normally cannot block spoofed requests that have already traversed multiple external networks. Source validation must be deployed as close to the originating network as possible, typically by ISPs, hosting providers, or organizations managing source networks.

## 11. Hardening UDP Services Against Reflector Abuse

Administrators should audit listening UDP services and expose only what is strictly needed.

- Do not run open DNS resolvers unintentionally; restrict recursion to authorized networks/clients.
- For authoritative DNS, use Response Rate Limiting (RRL) or equivalents where appropriate to curb abnormal replies.
- Restrict NTP query/control to required peers; disable unnecessary admin commands and keep versions updated.
- Never expose internal-only UDP discovery, management, or cache services directly to the Internet.
- Enforce ACLs by source/destination, interface, and service; close unused listeners.
- Limit response sizes and counts according to protocol policies.
- Monitor response/request ratios, packet rates, and abnormal query patterns.

Do not block all UDP indiscriminately. DNS, NTP, VPNs, QUIC, voice, and many critical services rely on UDP. Apply policies tailored to actual services and requirements.

## 12. Rate Limiting and Response Control

Rate limiting restricts the resources a service spends responding. It can be applied at multiple tiers:

- Per-client or per-prefix limits for services with trustworthy source identities.
- Global response budgets to protect service CPU/bandwidth.
- Response Rate Limiting on authoritative DNS to curb abnormal repetitive replies.
- Capping response size, record count, or verbosity.
- Challenge/cookies or source authentication before sending large responses, if protocol-supported.
- Prioritizing valid requests and bounding queues under overload.

Rate limiting by source IP alone can be ineffective when sources are spoofed or when many clients share an IP behind NAT. Conversely, overly tight per-IP limits can block many legitimate users. Combine prefixes, application identities, request types, global budgets, and anomaly detection when possible.

## 13. Defense at the Victim and Upstream

If traffic already saturates the link into an organization, a server-side firewall cannot reclaim bandwidth consumed before packets reach the firewall. Upstream handling is required:

1. Contact the ISP/hosting provider or activate pre-arranged DDoS protection services.
2. Provide destination IP/prefix, protocol, port, start time, bit rate/PPS, and flow evidence.
3. Request upstream edge filtering or scrubbing; avoid overly broad self-blocks without identifying legitimate traffic.
4. Use Anycast or service distribution where architecture and providers support it.
5. Use ACL/RTBH/Flowspec strictly following ISP- and organization-approved procedures, as route blackholing drops all traffic to the affected address.
6. After load subsides, verify UDP services, conntrack, socket queues, and applications to confirm recovery.

**RTBH (Remote Triggered Black Hole)** can protect the rest of the network by discarding traffic toward an attacked destination, while also making that destination unreachable. It is a last resort when protecting broader infrastructure outweighs availability of a single service.

## 14. Incident Response During an Active Event

A concise runbook should clearly assign roles for network monitoring, service operations, and upstream coordination.

1. Confirm scope: single IP/port or multiple services; identify start time and affected users.
2. Record baseline and current bit/s, PPS, drops, CPU, conntrack, UDP socket drops, and latency.
3. Determine whether traffic is direct or shows reflection traits; you do not need exact attacker attribution before starting mitigation.
4. Enable pre-tested mitigation policies: narrow ACLs, rate limits, response limiting, or upstream scrubbing.
5. Protect essential services and avoid inadvertently blocking legitimate DNS/NTP/VPN/QUIC.
6. Monitor the impact of each change, rolling back if legitimate traffic is disrupted.
7. Preserve necessary flow records, packet samples, and logs for post-incident investigation.
8. Post-incident, review public UDP services, source validation, rate limits, capacity, and ISP escalation workflows.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| UDP has no handshake so all UDP is dangerous | Risk depends on service, authentication, source validation, and policy; many UDP apps are completely legitimate |
| Reflection and amplification are the same concept | Reflection uses a third party to send responses; amplification occurs when responses are larger than requests |
| Blocking UDP at the server stops volumetric DDoS | If the uplink is saturated, blocked traffic still consumes bandwidth before reaching the server |
| Rate limiting by source IP alone is enough | Source IPs can be spoofed or shared; multi-signal and upstream controls are needed |
| Disabling all UDP is the best defense | Breaks DNS, NTP, VPNs, QUIC, voice, and essential services |
| Adding conntrack capacity solves every UDP flood | Does not solve link saturation or packet-rate exhaustion on other devices |
| Any UDP traffic from many sources is reflection | Correlate request/response patterns, flow direction, baselines, and service behavior before concluding |

## 16. Key Takeaways

- UDP floods can target bandwidth, packet processing, conntrack, or applications.
- Reflection uses third-party services to send replies to the request's source address; amplification occurs when responses exceed requests.
- UDP does not authenticate source IPs at the transport layer; source address validation reduces spoofing ability.
- BCP 38/84, ingress/egress filtering, and topology-appropriate uRPF can stop spoofed packets from leaving source networks.
- Hardening DNS, NTP, and public UDP services reduces abusable reflectors.
- Rate limiting and response limiting protect services, yet must avoid blocking legitimate clients.
- Monitor bit/s, packet/s, flow counts, conntrack, socket drops, and latency together.
- When the uplink is saturated, ISP or upstream scrubbing is required; a server firewall cannot reclaim lost bandwidth.
- Anycast, ACLs, FlowSpec, and RTBH involve trade-offs in scope and reachability; apply per approved runbooks.
- Save necessary flow evidence and packet samples, then review source validation, exposed UDP services, and capacity.
