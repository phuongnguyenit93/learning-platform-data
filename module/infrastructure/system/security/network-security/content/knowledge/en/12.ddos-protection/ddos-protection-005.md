# UDP amplification in DDoS attacks and defense

## Learning objectives

After this lesson, you can:

1. Explain how **UDP reflection** and **UDP amplification** combine in a distributed denial-of-service (DDoS) attack, including the role of spoofed source IPs and UDP responder services.
2. Distinguish **byte amplification factor**, **packet amplification factor**, **bits per second (bps)**, and **packets per second (pps)**, and understand their limitations during incident analysis.
3. Identify signs of reflected traffic in **NetFlow/IPFIX, firewalls, DNS logs, packet captures, and ISP/cloud telemetry**, while separating indicators from conclusive proof.
4. Design defenses across the **source network**, **abusable UDP servers**, and **targeted victim network** using source address validation, query restrictions, rate limiting, upstream filtering, Anycast, and scrubbing services.
5. Build a response runbook covering **detection → triage → upstream coordination → mitigation → service verification → recovery → postmortem**, without accidentally blocking legitimate DNS or UDP services.
6. Practice calculating and interpreting DDoS signals on **offline synthetic datasets** without generating reflection traffic or disrupting live systems.

## 1. What is UDP amplification?

**UDP amplification** is the phenomenon where a relatively small UDP request triggers a substantially larger response. In a DDoS scenario, attackers combine this with **reflection**: causing one or more UDP services to send replies toward a victim's IP address, overwhelming bandwidth or processing capacity.

Three distinct parties must be separated:

- **Spoofed request source:** transmits UDP requests carrying the **victim's IP as the source address** instead of the sender's real address.
- **Reflector:** a UDP service that receives the request and replies to the source IP inside the packet; it is often a legitimate third-party system being abused rather than a compromised host.
- **Victim:** the target receiving massive volumes of unsolicited replies, risking saturation of links, network gear, firewalls, load balancers, or applications.

```mermaid
flowchart LR
    A["Request sender\nSpoofed source IP"] -- "Small UDP request\nsource IP = victim IP" --> R["UDP service\ncapable of replying"]
    R -- "Larger UDP response\nsent to victim IP" --> V["Victim\nlink / firewall / server"]
    R2["Many other reflectors"] -. "Simultaneous responses" .-> V
    V --> D["Availability degradation"]
```

**Reflection** describes redirecting reply traffic to the victim. **Amplification** describes replies carrying **more traffic volume than the requests**. An incident can involve reflection with low amplification, or feature large responses during completely legitimate UDP communication **with no attack at all**.

### 1.1. Why UDP enables this pattern of abuse

UDP is a transport protocol **without a UDP-layer connection-establishment handshake** like TCP. A UDP header contains source port, destination port, length, and checksum. UDP itself provides no mechanism to verify sender identity before the application generates a response.

When an originating network **fails to filter packets carrying spoofed source IPs**, a sender can emit packets bearing an unauthorized source address. If an exposed UDP service replies without adequate validation, responses travel to the victim.

This **does not mean every UDP service is vulnerable to amplification**. Many protocols cap response sizes, require authentication, validate addresses, or use challenges/cookies to restrict large replies to unverified sources. Application protocols over UDP often implement their own safeguards.

### 1.2. Related concepts

| Term | Meaning | Defensive perspective example |
|---|---|---|
| **DDoS** | Multiple sources/traffic degrading availability | Internet uplink saturated |
| **UDP reflection** | UDP responses redirected to victim IP | Victim receives DNS responses it never queried |
| **UDP amplification** | Response size or total volume exceeds request | Small request generates large reply |
| **IP spoofing** | Source IP does not represent actual packet origin | Source network lacks source address validation |
| **Reflector** | Responder server abused to bounce traffic | Open DNS resolver answering arbitrary external clients |
| **Volumetric attack** | Attack aimed at filling link capacity | Inbound bps exceeds link capacity |
| **State/resource exhaustion** | Pressures state tables, CPU, or processing limits | Firewall hits high pps even before max bps |
| **Scrubbing** | Filtering traffic on high-capacity infrastructure before forwarding clean traffic | ISP/CDN/DDoS provider filters upstream |

UDP amplification is a **network-flow attack pattern**, not a single software vulnerability with one universal fix across all services.

## 2. Threat modeling

### 2.1. Assets, trust boundaries, and impact

For a web or API service, assets to protect include:

- **Public IPs/VIPs**, Internet links, and ISP peering/transit circuits.
- Perimeter firewalls/routers, ACLs, NAT, state/conntrack tables, and forwarding CPUs.
- Load balancers, authoritative DNS, reverse proxies, and application hosts.
- Detection systems (IDS/IPS), telemetry, SIEM, and out-of-band (OOB) management channels.
- Dependencies on DNS providers, CDNs, cloud regions, and backup links.

Key trust boundaries include **source network → Internet/ISP**, **ISP → enterprise perimeter**, **perimeter → service network**, and **DDoS filter → backend**.

The primary security goal threatened is **Availability**. However, hasty incident responses can create **Confidentiality** and **Integrity** risks—such as opening `any-any` firewall rules, bypassing administrative access controls, or leaving unmonitored bypass paths active.

### 2.2. Roles of participants in an incident

| Role | Exposure / risk | Relevant defensive controls |
|---|---|---|
| **Network originating spoofed packets** | Allows invalid source-IP traffic onto the Internet | Egress/ingress source address validation, anti-spoofing |
| **Reflector service** | Unintentionally replies to unverified sources | Client restrictions, reduced/capped responses, rate limits, auth where applicable |
| **Victim** | Receives unsolicited UDP traffic overloading links or gear | Upstream DDoS mitigation, filtering, scrubbing, capacity, failover |
| **ISP/cloud provider** | Must protect transit links and manage peering | Source validation, controlled FlowSpec/RTBH, contracted scrubbing/Anycast |
| **SOC/NOC** | Risks misclassifying legitimate traffic or over-blocking | Multi-point telemetry, runbooks, coordination, rollback-ready actions |

An enterprise can simultaneously be a **victim** of reflection and the **owner of a misconfigured UDP service abused as a reflector**. Audit both inbound and outbound traffic.

## 3. Mechanics of reflection and amplification from a traffic view

Conceptually, the event sequence runs as follows:

1. A host emits UDP requests with an invalid source address pointing to the victim.
2. A public UDP service processes the request per its normal operation.
3. The service sends its reply to the source IP recorded in the packet—reaching the victim.
4. Simultaneous replies from many reflectors load the victim's links or devices.
5. Once bandwidth or processing limits are exceeded, legitimate traffic suffers latency, packet loss, or timeouts.

This lesson examines **mechanics and defensive controls** only; it does not instruct how to craft spoofed traffic, harvest reflectors, or launch Internet floods.

### 3.1. Metrics that must not be conflated

**Bandwidth Amplification Factor (BAF)** can be expressed simply by payload:

```text
BAF_payload = total response payload bytes
              ----------------------------
              total request payload bytes
```

Purely mathematical example: a hypothetical interaction has **70 bytes of request payload** and **1,400 bytes of response payload**:

```text
BAF_payload = 1,400 / 70 = 20x
```

This is a **payload-only ratio** for illustration, **not a fixed constant per protocol**. On the wire, real traffic includes IP/UDP headers, Ethernet framing, encapsulation, fragmentation, retransmissions at other layers, batching, and multiple messages. Always state **which layer** a measurement represents.

**Packet Amplification Factor (PAF)** compares response packet count to request packet count; a large reply may fragment into multiple IP packets depending on MTU and path behavior. PAF need not equal BAF.

**Bits per second (bps)** measures bit rate and relates to link saturation. **Packets per second (pps)** measures packet rate, critical when devices must process many small packets. A pps spike can strain CPU/packet forwarding well before bps reaches link limits.

**Basic rate formulas**:

```text
rate_bps = (bytes_observed_in_window * 8) / window_seconds
rate_pps = packets_observed_in_window / window_seconds
```

For example, 750 MB using the **decimal definition** (`750,000,000 bytes`) observed over 60 seconds:

```text
rate_bps = 750,000,000 * 8 / 60 = 100,000,000 bps = 100 Mbps
```

That figure gives only the **window average**, not the peak burst rate or per-flow distribution. Track peak rates and shorter intervals too.

### 3.2. Large UDP responses can be completely legitimate

Do not flag every UDP response larger than its request as an attack:

- DNS legitimately returns multi-record responses of varying sizes.
- Real-time media protocols naturally exhibit variable packet rates and sizes.
- Telemetry, monitoring, discovery, or internal protocols may use UDP legitimately.

**Security indicators** lie in **traffic patterns, origin, session verifiability, volume, timing, and impact**, not the byte ratio of one isolated transaction.

## 4. UDP service groups to audit

Many UDP protocols reply without strong UDP-layer source verification. Certain implementations, versions, or configurations **can** be abused as reflectors/amplifiers.

| Service group | Legitimate function | Defensive risks to evaluate |
|---|---|---|
| **DNS resolver/authoritative** | Answers domain queries and DNS records | Resolvers allowing recursion to unauthorized clients; large responses; rate-limiting config |
| **NTP** | System clock synchronization | Unnecessary query/control modes, client restrictions, implementation versions |
| **SSDP/UPnP** | Local network service/device discovery | Discovery services exposed to the Internet or crossing internal boundaries |
| **CLDAP/LDAP over UDP** | Directory/discovery operations | Unnecessary public exposure of responder services |
| **Memcached over UDP** | Legacy/version-dependent transport | Unneeded UDP listeners, cache services exposed outside app zones |
| **Game/discovery/management services** | Discovery, status, application data | Unauthenticated or overly verbose replies; audit per product |

**Not every server in these groups is exploitable.** Abuse potential depends on software version, configuration, patches, access controls, authentication, and response caps. Modern deployments frequently disable or restrict legacy UDP modes.

### 4.1. DNS: separating recursive resolvers from authoritative servers

**Recursive resolvers** resolve names on behalf of authorized clients. If configured to accept recursion from arbitrary Internet clients, a resolver invites abuse and unwanted resource consumption.

Controls:

- Restrict recursion strictly to **authorized clients or subnets**, such as defined internal LANs or VPN pools.
- Separate **recursive** and **authoritative** roles where practical to shrink blast radius.
- Enable **DNS Response Rate Limiting (RRL)** where supported, tuned while monitoring false rejections.
- Disable unnecessary features/queries and bound response sizes within compatibility requirements.
- Consider **DNS Cookies** where supported and compatible: they reduce the utility of some spoofed queries, yet **do not replace recursion ACLs or source-network anti-spoofing**.
- Protect critical authoritative DNS via Anycast/capacity and provider DDoS runbooks.

**DNSSEC** ensures DNS data authenticity and integrity, not complete amplification immunity. In some contexts DNSSEC records enlarge responses; tune EDNS, UDP buffer sizes, and TCP fallback rather than **recklessly disabling DNSSEC just to shrink packet sizes**.

### 4.2. NTP: keep only essential time-sync features

NTP keeps clocks accurate for TLS validation, log correlation, and distributed systems. However, statistical or control modes rarely need public Internet exposure.

- Enable only necessary time-sync functions; **disable or restrict legacy control/monitoring commands** per vendor guidance.
- Restrict administrative clients and authorized sources when not serving the public.
- Patch software, audit versions, and review query policies.
- Provision adequate NTP capacity and monitor request/response rates alongside clock accuracy.

**Never block all NTP across critical operational infrastructure** without an alternate time source; clock drift undermines DDoS forensics and authentication mechanisms.

### 4.3. SSDP, CLDAP, caching, and internal services

Discovery and caching services generally belong strictly inside **application or internal networks**. Where public access is unnecessary, enforce host firewalls, ACLs, cloud security groups, and segmentation to **block inbound UDP from the Internet**.

For unused services, **disable the listener** rather than merely hiding the port behind NAT. For required services, define valid client sets and apply product-supported authentication, cookies, or response limits.

## 5. Detecting UDP reflection/amplification at the victim

When targeted, a victim receives large volumes of **UDP replies never legitimately initiated by its own applications**. Yet **source port alone** never proves an attack, since legitimate services share the same ports.

### 5.1. Common indicators

- **Inbound UDP bps/pps** climbs sharply above service- and time-matched baselines.
- Inbound packets arrive from **many distinct source IPs**, often public responder servers.
- Traffic focuses on one or a few enterprise **target IPs/VIPs**, sometimes across unusual destination ports.
- High share of response-like protocol traffic with no matching outbound queries in app telemetry.
- Firewalls record rising **blocked or "unsolicited" UDP**, or abnormal spikes in state/conntrack/CPU.
- ISP/scrubbing telemetry shows volumes exceeding perimeter uplink capacity while sensors behind the firewall **see only a fraction**.
- Legitimate services suffer rising latency, timeouts, or packet loss alongside the abnormal influx.

**Baseline deviations** help, yet must be checked against backups, streaming, scaling, migrations, or route shifts. Relying on bps alone in high-volume environments yields false positives.

### 5.2. Important fields in NetFlow/IPFIX

| Field or group | Purpose | Caveats |
|---|---|---|
| `sourceIPv4Address/sourceIPv6Address` | Identifies responding endpoint seen by sensor | Likely a reflector; do not assume it is the attacker |
| `destinationIPv4Address/destinationIPv6Address` | Victim/VIP receiving traffic | NAT/Anycast can alter observed addresses |
| `protocolIdentifier` | Isolates UDP and compares against other traffic | Not every UDP flow is reflection |
| `sourceTransportPort` | Hints at responder service type | Only a clue; port numbers do not verify payload |
| `destinationTransportPort` | Shows ports receiving replies at victim | Varies by protocol and NAT mappings |
| `octetDeltaCount/packetDeltaCount` | Computes bps/pps | Must account for sample rate and export window |
| `flowStart*/flowEnd*` | Establishes timing, duration, and chronology | Exporters often lag or aggregate flows |
| `ingressInterface/egressInterface` | Identifies path and entry point | May be absent in limited cloud telemetry |
| `tcpControlBits` | Analyzes TCP flows during correlation | Inapplicable for establishing UDP state |

**IPFIX is a family of templates; not all devices export identical fields.** With sampled NetFlow, observed bytes are estimates requiring normalization per exporter rules; never multiply blindly when sampling rates are unknown.

### 5.3. Distinguishing vantage points

```text
[Internet] --> [ISP / Scrubbing] --> [Edge Router] --> [Firewall] --> [Backend]
                 1                  2                3             4
```

- **Point 1:** observes nearly full attack volume prior to filtering; suited for sizing upstream capacity.
- **Point 2:** sees post-scrubbing or diverted traffic; low numbers here do not mean the attack shrank at the source.
- **Point 3:** reveals firewall state, drops, rule hits, and appliance load.
- **Point 4:** reflects actual traffic reaching the backend and user-facing quality.

Once the Internet link saturates ahead of the firewall, **internal firewall blocks cannot restore uplink bandwidth**. Coordinate upstream to shed unwanted traffic before it consumes the link.

## 6. Calculating baselines and alert thresholds

Monitoring should combine **rates**, **ratios**, and **service context** instead of a lone bps cutoff.

### 6.1. Core measurements

```text
UDP_in_bps = 8 * inbound_udp_bytes / window_seconds

UDP_in_pps = inbound_udp_packets / window_seconds

udp_share = inbound_udp_bytes / all_inbound_bytes
            (compute only when denominator > 0)

unique_sources = distinct source IPs hitting a destination within window

drop_ratio = firewall_dropped_packets / firewall_observed_packets
             (on consistent traffic slice, guarding against 0 denominator)
```

For windowed calculations, verify **event time**, clock skew, window length, log lag, and protected address scope. Five-minute averages can smooth away sharp 10–20 second bursts.

### 6.2. Service- and time-specific baselines

Never lump together:

- An authoritative DNS node with an HTTPS API that rarely touches UDP.
- A VPN gateway with internal workstations.
- A streaming/gaming host with a backup system.
- Business hours with overnight windows, peak events, or release windows.

Use **P95/P99 or median/MAD** statistics per role paired with an absolute safety ceiling tied to **uplink/device capacity**. Do not treat `3σ` or an arbitrary multiplier as automatic proof of attack.

Good detectors also track **source diversity**, **application type**, **response-like metadata**, **correlating backend outbound requests**, and changes after provider mitigation engages.

### 6.3. Actionable alert template

```json
{
  "event_type": "network.ddos.udp_reflection_suspected",
  "alert_id": "ddos-20261128-004",
  "occurred_at": "2026-11-28T05:30:00Z",
  "window_seconds": 60,
  "destination_asset": "public-vip-01",
  "destination_ip": "203.0.113.20",
  "observed": {
    "udp_inbound_bytes": 750000000,
    "udp_inbound_packets": 600000,
    "unique_source_ips": 4200,
    "estimated_bps": 100000000,
    "estimated_pps": 10000
  },
  "baseline": {
    "window": "same-hour-normal",
    "median_udp_bps": 12000000,
    "model_version": "net-ddos-v3"
  },
  "sensor": {
    "location": "provider-ingress",
    "sampling_known": true
  },
  "classification": "suspected_reflection",
  "recommended_action": "validate_traffic_and_contact_upstream"
}
```

This uses **synthetic values**: `estimated_bps`/`estimated_pps` derive from the window. Labeling `suspected_reflection` **does not prove** those 4,200 source IPs are attackers—many may simply be abused legitimate responders.

## 7. Separating reflection DDoS from operational faults and legitimate traffic

| Observation | Often mistaken for DDoS | How to verify |
|---|---|---|
| Many DNS responses entering resolver | Resolver serving heightened user demand | Cross-check queries/responses, cache behavior, and DNS role |
| Rising UDP/443 | QUIC/HTTP/3 growth after rollout | Check deployment schedules, observable SNI/metadata, backend metrics |
| Diverse source IPs | Public service naturally serving global clients | Separate client requests from server replies per protocol |
| UDP from well-known ports | Legitimate application service traffic | Inspect valid payload/metadata, session context, app logs |
| Rising drop ratio | New firewall rule blocking valid traffic | Review change tickets, rule versions, and drop reasons |
| Bps spike | Backups, replication, streaming, event load | Check asset owners, schedules, and seasonal baselines |
| Backend unresponsive | Non-DDoS DNS/TLS/app outage | Probe multiple paths, server health, error rates, network telemetry |

**Avoid deciding solely from UDP ports 53, 123, 1900, or 11211.** Source ports vary and packets can be spoofed. Confirm across multiple signals and measure impact.

## 8. Source-network prevention: stopping IP spoofing

Reducing spoofing capability is one of the **root-cause preventions** for reflection attacks.

### 8.1. BCP 38 — Source Address Validation

**BCP 38** (RFC 2827) recommends network filtering so egress packets cannot bear source addresses outside prefixes authorized for that network. Proper enforcement prevents local hosts from emitting requests spoofed as victims elsewhere.

Conceptual policy logic:

```text
Customer/network A is assigned registered prefixes
  -> allow egress packets whose source falls within valid prefixes
  -> deny traffic whose source falls outside that scope
  -> log/count hits per policy to catch misconfigurations
```

**Do not assume a single static ACL always suffices.** In multihomed networks, asymmetric routing, VPN/tunnel setups, or cloud environments, source validation must match topology.

### 8.2. BCP 84 and uRPF

**BCP 84** (RFC 3704) addresses source filtering in multihomed networks. **Unicast Reverse Path Forwarding (uRPF)** validates whether the return path to a packet's source IP is plausible.

- **Strict uRPF** requires the best return route to exit the same interface the packet arrived on; prone to false positives under **asymmetric routing**.
- **Loose uRPF** verifies that some route to the source exists in the routing table; weaker against spoofing than strict mode and must match topology.
- **ACL/prefix-based filtering** or enhanced/feasible-path uRPF variants may fit better depending on network design.

Apply checks where **source ownership is actually known**, such as customer access routers, edges, or SDN policies. Both ISPs and enterprises share responsibility for anti-spoofing.

**Inbound filtering at the victim alone never stops spoofed emissions elsewhere**; broad adoption across source networks and responder hardening shrink overall Internet risk.

## 9. Hardening UDP services against reflector abuse

Organizations running DNS, NTP, discovery, or caching services must verify whether they **accept queries from unauthorized clients** or generate oversized/unbounded replies.

### 9.1. Inventory and service policy

1. Inventory every **UDP listener** with asset, IPv4/IPv6, zone, owner, and purpose.
2. Classify whether each service **requires public exposure** or should remain internal.
3. For internal services, restrict sources via firewalls/ACLs/security groups and remove public exposure.
4. Disable legacy or unused modes per vendor documentation.
5. Patch firmware/software and enable supported authentication or validation mechanisms.
6. Cap response rates and resources while testing to preserve legitimate queries.
7. Monitor response rates, request sources, error rates, and service health.
8. Tie controls into change management, post-deploy verification, and periodic audits.

### 9.2. DNS response rate limiting (RRL)

RRL helps **authoritative DNS servers** curb repeated amplification patterns where supported. Implementations differ in bucket accounting, slip/truncation behavior, and compatibility.

Key considerations:

- Authoritative DNS serves real users via shared recursive resolvers; overly tight limits raise resolution failures.
- Anycast distributes traffic but alters placement and observability; it does not eliminate spoofing.
- DNSSEC and EDNS alter response sizes and behavior; test compatibility carefully.
- RRL does not replace source-network anti-spoofing, recursion access controls, or volumetric traffic monitoring.

### 9.3. Address validation and anti-amplification principles

Some UDP application protocols incorporate **challenges, cookies, or tokens** to cap replies sent to unverified addresses. For example, **QUIC** enforces anti-amplification byte caps prior to client address verification (per RFC 9000).

Do not blindly apply QUIC's specific ratios or mechanics to **DNS, NTP, or arbitrary UDP protocols**; each protocol has distinct rules and implementation details.

## 10. Victim defense: coordinating perimeter and upstream controls

### 10.1. Why internal firewall blocking can be too late

Suppose an enterprise Internet link has bounded capacity. If reflected UDP traffic **fills the uplink ahead of the firewall**, dropping packets on the firewall still leaves real users unable to reach services.

Deploy defense in depth:

```mermaid
flowchart LR
    I["Internet traffic"] --> U["ISP / upstream filtering"]
    U --> S["Scrubbing / DDoS provider"]
    S --> E["Edge router / firewall"]
    E --> A["Load balancer / application"]
    T["SOC/NOC + telemetry"] -.-> U
    T -.-> S
    T -.-> E
    T -.-> A
```

- **Upstream filtering:** sheds unwanted packets ahead of the enterprise uplink.
- **Scrubbing center:** analyzes and filters traffic on higher-capacity infrastructure before forwarding clean traffic.
- **Anycast:** distributes ingress across multiple PoPs, effective for services like DNS/CDNs; not automatically sufficient for every DDoS or app.
- **Edge firewall/ACL:** enforces policies on residual perimeter flows by IP/port/protocol and rate within appliance limits.
- **Host/application protection:** enforces rates, authorization, resource caps, and graceful handling; cannot recover an already saturated uplink.

### 10.2. Mitigation tools requiring careful evaluation

| Mechanism | Role | Risks or conditions |
|---|---|---|
| **Provider-managed DDoS protection** | Upstream analysis/filtering at large scale | Depends on provider, diversion method, and coverage |
| **BGP FlowSpec** | Distributes flow-filtering rules across participating routers | Requires strict rule authorization, scope, synchronization, and false-positive care |
| **RTBH (Remotely Triggered Black Hole)** | Drops all traffic to a target prefix to shield broader infrastructure | **Cuts legitimate traffic to the target too**; last-resort tool requiring rollback |
| **Upstream ACLs/rate limiting** | Caps traffic matching defined criteria | Risks collateral damage, especially on legitimate DNS/UDP apps |
| **Anycast/CDN** | Distributes load and increases volumetric tolerance | Routing/app constraints apply; does not guarantee zero outages |
| **Auto-scale/backend capacity** | Improves handling of legitimate surges | Does not cure saturated Internet links or upstream state exhaustion |

**Never deploy FlowSpec, RTBH, or production route changes solely off an unverified anomaly threshold.** Require change/incident governance, approvers, time bounds, impact forecasts, telemetry, and clear rollback paths.

### 10.3. Special considerations for DNS and UDP/443

If the victim runs **authoritative DNS**, blocking all UDP/53 can break domain resolution globally. If serving **HTTP/3**, blocking UDP/443 may force clients onto TCP/443 (where supported) or trigger errors depending on configuration.

Mitigations must separate **protected essential services** from **suspicious flows** using source/destination/application policies and provider telemetry. Broad protocol blocks demand thorough collateral-impact review.

## 11. UDP amplification DDoS response runbook

### Phase 1 — Confirm and triage

1. Record start time, alert source, and affected **addresses/VIPs**.
2. Inspect **bps, pps, source counts, source port/protocol distribution, and destination ports** at appropriate vantage points.
3. Correlate **latency, packet loss, app errors, and uplink/firewall/CPU health**, not just alert counts.
4. Check whether traffic looks like **unsolicited replies** or correlates with valid outbound requests.
5. Check legitimate operational events: releases, backups, QUIC migrations, DNS spikes, ISP rerouting.
6. Set initial classification: **suspected reflection/amplification** or inconclusive, recording confidence.

### Phase 2 — Contain impact

- Map primary ingress, saturation points, and any backup routes.
- Prioritize services requiring immediate continuity: DNS, web, VPN/IdP, critical portals.
- Rely on **upstream telemetry** when internal links are already congested.
- Avoid mistaking **reflector IPs** for primary attackers or blocking whole countries/ASNs without collateral assessment.

### Phase 3 — Controlled mitigation

- Engage ISP/CDN/cloud/DDoS providers per contracted runbooks and emergency contacts.
- Share targets, timelines, traffic profiles, impact levels, and sanitized telemetry.
- Request **upstream mitigation** if uplinks near saturation; confirm which rules apply and where.
- Apply targeted rate/filter policies where traffic separates cleanly; never block essential services solely by source port.
- For emergency blackholes, explicitly document sacrificing VIP reachability, approver, expiration, and withdrawal trigger.
- Monitor both protected services and **dependent services** to catch collateral drops.

### Phase 4 — Verify effectiveness

| Question | Evidence |
|---|---|
| Did upstream attack volume drop under filtering? | Provider metrics and pre/post-scrubbing counters |
| Is the uplink still saturated? | Edge interface bps/pps, packet drops/errors |
| Have real applications recovered? | Multi-location synthetic probes, latency, success rates |
| Is legitimate DNS/UDP uninterrupted? | Resolver/authoritative logs, error rates, test queries |
| Are firewall/conntrack/CPU stable? | Device health, session counters, packet drops |
| Are backup paths bypassing controls? | Verified routes, ACLs, and flow paths |
| Do emergency rules have owners and expirations? | Change/incident tickets, policy versions, audits |

**Lower bps with persistently low request success** is not recovery. DNS, TLS, NAT state, routing, or backend bottlenecks may linger after volume drops.

### Phase 5 — Recovery and postmortem

1. Gradually revert to normal policies once traffic stabilizes; watch before/during/after metrics.
2. Remove temporary emergency rules, especially broad FlowSpec/blackhole/ACL entries.
3. Reconcile active policy versions, routes, and bandwidth caps against baseline configs.
4. Archive timelines, telemetry, impact figures, and decisions made.
5. Audit whether the enterprise operates any **open reflectors**; harden configs and alerts.
6. Refine thresholds/runbooks and review upstream capacity and contacts with the ISP.
7. Re-test HA/failover, DNS recovery, and OOB management channels.

## 12. Safe lab: reading aggregated traffic statistics

This lab **generates zero UDP packets**, queries no public DNS/NTP servers, and tests no reflectors. All figures are synthetic datasets for monitoring practice.

### 12.1. Scenario

A service has two measurement points:

- **Provider ingress:** observes total inbound traffic prior to scrubbing.
- **Customer edge:** observes residual traffic after scrubbing.

Simulated 60-second window data:

| Window | Provider ingress UDP bytes | Provider ingress UDP packets | Customer edge UDP bytes | Notes |
|---|---:|---:|---:|---|
| T1 | 90,000,000 | 80,000 | 85,000,000 | Baseline |
| T2 | 96,000,000 | 85,000 | 89,000,000 | Baseline |
| T3 | 92,000,000 | 82,000 | 86,000,000 | Baseline |
| T4 | 750,000,000 | 600,000 | 110,000,000 | Surge and mitigation |
| T5 | 680,000,000 | 560,000 | 105,000,000 | Upstream still elevated |
| T6 | 105,000,000 | 95,000 | 96,000,000 | Near baseline |

Sample calculation for T4:

```text
Ingress bps = 750,000,000 * 8 / 60
            = 100,000,000 bps = 100 Mbps

Ingress pps = 600,000 / 60 = 10,000 pps

Customer edge bps = 110,000,000 * 8 / 60
                  ≈ 14.67 Mbps

Byte delta between points = 640,000,000 over 60 seconds
```

That delta **must not immediately be labeled "100% filtered attack traffic."** Vantage points can see **different traffic slices**, follow asymmetric paths, use sampling, or have misaligned counters/windows; verify before attributing the entire difference to scrubbing.

### 12.2. Offline calculation script

The following Python snippet **reads only hardcoded numbers**, opens no sockets, accesses no network, and generates zero traffic:

```python
windows = [
    ("T1", 90_000_000, 80_000, 85_000_000),
    ("T2", 96_000_000, 85_000, 89_000_000),
    ("T3", 92_000_000, 82_000, 86_000_000),
    ("T4", 750_000_000, 600_000, 110_000_000),
    ("T5", 680_000_000, 560_000, 105_000_000),
    ("T6", 105_000_000, 95_000, 96_000_000)
]

seconds = 60
for label, ingress_bytes, ingress_packets, edge_bytes in windows:
    ingress_mbps = ingress_bytes * 8 / seconds / 1_000_000
    ingress_pps = ingress_packets / seconds
    edge_mbps = edge_bytes * 8 / seconds / 1_000_000
    print(
        f"{label}: ingress={ingress_mbps:.2f} Mbps, "
        f"pps={ingress_pps:.0f}, edge={edge_mbps:.2f} Mbps"
    )
```

Expected partial output:

```text
T1: ingress=12.00 Mbps, pps=1333, edge=11.33 Mbps
T4: ingress=100.00 Mbps, pps=10000, edge=14.67 Mbps
T5: ingress=90.67 Mbps, pps=9333, edge=14.00 Mbps
```

**Unit note:** `Mbps` here uses `10^6 bit/s`; if source data reports MiB (`2^20 bytes`), convert consistently. The upstream-to-edge rate ratio does **not** equal the request/response amplification factor.

### 12.3. Contextual classification exercise

Assume at T4:

- Inbound UDP jumps sharply compared to T1–T3.
- Many sources exhibit **UDP response** characteristics while the application logs no matching outbound queries.
- The provider reports engaging filtering policies and confirms pre/post metrics.
- Customer edge volume drops, while legitimate DNS and HTTPS probes remain under active watch.

A prudent conclusion is: **suspected reflection/amplification causing volumetric traffic**, with confirmed surge and mitigation evidence; continue checking protocols, telemetry sources, and service health.

Evidence is insufficient to claim **total botnet size, real attacker IPs, actual amplification factor, or exactly which reflectors were abused**.

## 13. Monitoring and alerting design

Alerting should pair **attack pressure** metrics with **service health** metrics.

| Group | Metrics | Purpose |
|---|---|---|
| Network | Ingress bps, pps, interface utilization | Spot link saturation or packet-processing pressure |
| Flow | UDP share, unique source count, packet size distribution | Suggest volumetric response patterns |
| Firewall | Drop rate, conntrack utilization, CPU/memory | Detect bottlenecks on enforcement devices |
| DNS | Query/response volume, RCODEs, RRL counters | Identify DNS as victim or reflector and resolution impact |
| Provider | Pre/post mitigation rates, active filters, route health | Confirm upstream effectiveness |
| Application | Availability, p95/p99 latency, error rates | Measure final impact on real users |
| Operations | Time to detect/mitigate/restore, emergency-rule age | Evaluate response execution |
| Data quality | Sample rate, log gaps, late data, NTP drift | Prevent misdiagnosis from blind spots |

Group metrics by **VIP/application/zone** and raise separate alerts if **collectors stop receiving logs**. When primary sensors fail under load, ISP, cloud, and application monitoring prevent total blindness.

### 13.1. Conceptual alerting logic

```text
HIGH UDP PRESSURE if:
  inbound_udp_bps exceeds calibrated baseline
  AND (interface_utilization is high OR packet_drops/latency rise)
  AND telemetry quality is sufficient for assessment

SUSPECTED REFLECTION if additionally:
  response-like UDP flows spike abruptly
  AND sources are distributed / application lacks matching outbound requests
  AND no legitimate operational change explains the shift

ACTION:
  create incident + notify NOC/SOC + gather upstream metrics
  never auto-blackhole an entire VIP from a single alert
```

This logic illustrates **monitoring rules**, not vendor syntax. Actual thresholds must be tuned to your infrastructure with false-positive checks and protections for legitimate services.

## 14. Responsible defense testing

Testing runbooks does not require **creating a real DDoS**. Safer options include:

1. **Tabletop exercises:** simulate an incident timeline; verify teams know who calls the ISP, what evidence to hand over, and approval chains.
2. **Synthetic telemetry replay:** feed synthetic logs/flows into an isolated test environment to validate dashboards, thresholds, and alerts.
3. **Pre-arranged provider drills:** leverage contracted provider testing capabilities within strict scope and schedule windows.
4. **Configuration audits:** verify ACLs, recursion policies, response limiting, anti-spoofing, routes, and UDP service exposure.
5. **Functional lab tests:** confirm legitimate clients still use DNS/NTP/apps after defensive changes without sending saturating loads.
6. **Failover/recovery tests:** verify backup paths enforce proper security policies and monitoring.

### 14.1. Acceptance matrix

| Test | Success criterion | Evidence |
|---|---|---|
| Egress source validation | Unauthorized source packets are rejected per policy | Policy review, authorized tests, counters |
| Recursive DNS restriction | Only authorized clients can use recursion | ACLs/configs, DNS access logs, functional tests |
| UDP service inventory | Every listener has an owner and valid exposure | Asset inventory and firewall configs |
| DDoS alert replay | Simulated surge triggers alerts with right entity/severity | Rule version, event/ingest timestamps, alert payload |
| Detection data quality | NetFlow/IPFIX loss fires a coverage alert instead of showing "healthy" | Collector health, sampling metadata |
| Upstream escalation | NOC/SOC engages right provider contact and runbook | Tabletop notes, contact sheet, ticket |
| Mitigation impact | Legitimate traffic still reaches critical services | External probes and application metrics |
| Emergency-rule expiry | Filtering/blackhole rules carry owner, TTL, and rollback | Change ticket, config diff, audit |
| Recovery | Baseline policies and routes restored; service stable | Post-mitigation metrics and validation checks |
| Dual stack | IPv4 and IPv6 receive equivalent protection | Address inventory, firewall/route validation |

**Important:** Never "test" by sending spoofed requests to external DNS/NTP/reflector servers; doing so harms third-party infrastructure and creates a real DDoS.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming all UDP is suspicious | Breaks legitimate DNS, QUIC, VPN/VoIP | Service-specific baselines and application context |
| Treating reflector IPs as attackers | Misattribution and sweeping blacklists | Distinguish responders from true spoofed sources |
| Relying only on internal firewalls when uplinks saturate | Traffic already filled bandwidth ahead of the firewall | Coordinate ISP/upstream scrubbing |
| Believing blocking `UDP/53` is always safe | Breaks legitimate DNS resolution | Evaluate roles, traffic, and scoped policies |
| Setting DNS RRL too tight | Resolvers/authoritative servers fail real clients | Tune RRL and measure impact |
| Leaving resolver recursion open to the Internet | Invites abuse and resource drain | Restrict to approved clients; split roles |
| Skipping source address validation | Enterprise network abets spoofed traffic | Implement BCP 38/84 per topology |
| Watching only pps or only bps | Misses saturation at the other dimension | Track both bps/pps, sessions/CPU, and app health |
| Confusing pre- and post-scrubbing measurement points | Misstates attack volume and filter efficacy | Tag sensor locations, sampling, and windows |
| Aggressively blocking by one source port | Collateral damage to legitimate services | Correlate protocol, flows, and application state |
| Omitting TTLs on blackholes/FlowSpec | Service stays blocked after DDoS ends | Enforce TTLs, owners, approvals, and automated checks |
| Watching only internal post-ISP traffic | Blind to large upstream attacks | Combine provider + edge + backend dashboards |
| Losing telemetry when appliances overload | Unable to verify incident scope | Separate collectors and multi-point telemetry |
| Treating CDN/Anycast as DDoS immunity | Complacency over coverage and dependencies | Capacity planning and provider runbooks |

## 16. Review questions and suggested answers

**Q1.** How does UDP reflection differ from UDP amplification?

**Answer:** Reflection sends replies to an IP other than the actual sender via **spoofed source addresses**; amplification means replies exceed requests under a chosen metric. In DDoS they often combine, yet they are distinct concepts.

**Q2.** A UDP response has a 1,000-byte payload for a 50-byte request payload. Can we conclude this is an attack with BAF=20?

**Answer:** We can calculate **payload BAF = 1,000/50 = 20** for this **hypothetical interaction**, but cannot conclude an attack occurred. Verify request legitimacy, source identity, volume patterns, timing, and impact. Real on-the-wire BAF must specify the measurement layer.

**Q3.** Why doesn't blocking traffic at an internal firewall reliably solve UDP DDoS?

**Answer:** Once the ISP-to-enterprise link is saturated, packets dropped **after entering the uplink** have already consumed its bandwidth. Traffic must be filtered or scrubbed upstream ahead of the bottleneck.

**Q4.** What evidence distinguishes a reflector from the actual attacker?

**Answer:** Source IPs observed at the victim may belong merely to **responding servers**. Telemetry from originating networks and intermediate hops is needed to attribute spoofed emissions. Never assume reflectors are malicious actors.

**Q5.** Why does an authoritative DNS server with RRL still need an upstream DDoS plan?

**Answer:** RRL limits certain replies from that DNS server, yet inbound uplink volume or other layers can still exhaust. Pair it with segmentation, upstream filtering, capacity, appropriate Anycast, and service monitoring.

**Q6.** What problem does BCP 38 solve?

**Answer:** It helps originating networks **filter unauthorized source IPs**, curbing hosts emitting UDP packets spoofed as victim IPs. It does not stop all DDoS or replace victim-side defenses.

**Q7.** A victim IP sees surging UDP from source port 53. Should all UDP/53 be blocked immediately?

**Answer:** Never decide from port alone. Check legitimate enterprise DNS services, flow direction, applications, and telemetry, and coordinate with the ISP; blanket blocks can break DNS resolution.

**Q8.** After provider filtering cuts edge traffic by 80%, users still cannot reach the application. What should be checked?

**Answer:** Inspect DNS, routing/failover, firewalls/conntrack, TLS/load balancers, backend metrics, and multi-location synthetic probes. Lower traffic volume does not guarantee **service recovery**.

**Q9.** May we use a lab machine to send spoofed packets to public Internet UDP services to measure real-world amplification?

**Answer:** No. That affects out-of-scope infrastructure and directs unwanted traffic at victims. Rely on **simulated data, configuration audits, or pre-arranged provider tests**.

## 17. Checklist for designing UDP DDoS protection

- [ ] Inventory all public/internal UDP listeners, owners, purposes, and lifecycles.
- [ ] Identify services truly needing public access; lock down DNS recursion and internal NTP/discovery/cache services.
- [ ] Enforce **BCP 38/84/source validation** on managed networks, accounting for multihoming and asymmetric routing.
- [ ] Evaluate DNS RRL/cookies and product-supported response-limiting features.
- [ ] Build baselines for UDP bps/pps, byte/packet sizes, unique sources, and service mix per VIP/zone.
- [ ] Tag telemetry with location, sampling, event/ingest time, collector status, and IPv4/IPv6 coverage.
- [ ] Maintain independent visibility across ISP/cloud/scrubbing, edge, and backend to spot upstream saturation.
- [ ] Separate **suspected reflection** alerts from confirmed incidents without keying solely on source ports.
- [ ] Maintain contracts, contacts, and activation workflows for DDoS providers/ISPs.
- [ ] Require approvals, scopes, owners, TTLs, and rollback plans for rate/FlowSpec/RTBH policies.
- [ ] Run continuous health probes for DNS, web, APIs, VPNs, and critical dependencies.
- [ ] Design HA/Anycast/scrubbing aligned with capacity and failure domains.
- [ ] Log incident timelines, traffic metrics, and all emergency changes during response.
- [ ] Test via **synthetic telemetry/tabletops** or authorized labs without generating disruptive traffic.
- [ ] Post-incident, restore standard policies, retire exceptions, and update playbooks from lessons learned.

## 18. References

- [RFC 2827 / BCP 38 — Network Ingress Filtering](https://www.rfc-editor.org/rfc/rfc2827): curbing source-address spoofing at network edges.
- [RFC 3704 / BCP 84 — Ingress Filtering for Multihomed Networks](https://www.rfc-editor.org/rfc/rfc3704): source IP validation in multihomed networks.
- [RFC 4732 — Internet Denial-of-Service Considerations](https://www.rfc-editor.org/rfc/rfc4732): DoS models and defensive design considerations.
- [RFC 5358 — Preventing Use of Recursive Nameservers in Reflector Attacks](https://www.rfc-editor.org/rfc/rfc5358): preventing recursive DNS abuse in reflection.
- [RFC 7873 — Domain Name System (DNS) Cookies](https://www.rfc-editor.org/rfc/rfc7873): DNS cookie mechanism for mitigating certain spoofing patterns.
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085): guidelines for designing UDP applications, including congestion and anti-amplification considerations.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000): example of address verification and amplification limits in a UDP-based protocol.
- [RFC 7011 — Specification of the IPFIX Protocol](https://www.rfc-editor.org/rfc/rfc7011): IP flow telemetry standard.
- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final): organizing incident detection, analysis, and response (cross-check against current organizational policies).

**Key takeaway:** UDP reflection/amplification exploits **spoofed source addresses and responder services** to multiply traffic toward a victim. Effective defense requires **stopping spoofing at source networks, preventing local UDP services from acting as reflectors, and scrubbing attack traffic upstream before it saturates links**. Always classify using multiple evidence streams and judge mitigations by **legitimate service recovery**, not merely dropped packet counts.
