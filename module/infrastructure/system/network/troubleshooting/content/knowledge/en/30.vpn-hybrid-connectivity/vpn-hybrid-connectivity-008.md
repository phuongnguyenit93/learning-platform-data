# Isolating Site-to-Site Connectivity, Private Circuits, and Backup Internet Paths

An application in Data Center A calls `https://orders.corp.example/api/health` in Data Center B. Normally, traffic traverses a **leased private circuit**; when that link is interrupted, the system is expected to fail over to a **site-to-site IPsec VPN over backup Internet**. One day, monitoring shows the IPsec tunnel is `UP`, some BGP neighbors are `Established`, and gateway `ping` succeeds, yet HTTPS from the application subnet times out. Changing routes or restarting the VPN immediately risks dropping active sessions and destroying evidence.

Proper isolation requires separating **LAN, private circuit/Internet underlay, IPsec VPN IKE/IPsec, routing to the target subnet, NAT/firewalls, return path, and application DNS–TCP–TLS–HTTP**. The goal of this lesson in the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module is using packets, logs, routes, and counters at exact boundaries to pinpoint where traffic stops or misroutes, **without altering configurations by guesswork**.

> **Scope and safety:** Addresses `10.10.20.0/24`, `10.30.40.0/24`, `192.0.2.1`, `198.51.100.2`, and domain `corp.example` are illustrative only, not real IPs. Linux, VPN/firewall appliances, cloud VPNs, and SD-WANs use different tools and semantics. Read only authorized systems, and redact logs/captures to avoid exposing public peers, tenant IPs, or credentials. **Never** flush SAs/conntrack, disable IPsec, clear routes, shut down private circuits, tweak BGP preference, enable allow-all, disable mTLS, or run stress tests to “experiment”.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **private circuit**, **Internet underlay**, **site-to-site IPsec overlay**, and **end-to-end application path**.
2. Build a traffic matrix covering source/destination subnets, protocol, VRF, expected primary/backup paths, and return path.
3. Read IKE SA, CHILD SA, ESP/NAT-T, traffic selectors, SPIs, DPD, rekeys, and per-direction counters along with each signal's limitations.
4. Separate **policy-based** from **route-based VPNs**; inspect FIB, policy routing, VRF, route selectors, VTI/XFRM, and next hops.
5. Isolate faults across private circuits, BGP/BFD/static routes, and failover/failback to Internet VPN using timelines.
6. Analyze NAT, firewalls, asymmetric return paths, session state/conntrack, and source preservation.
7. Capture packets at **before encrypt, WAN ESP/UDP 4500, after decrypt, backend**, matching both directions and counter epochs.
8. Identify PMTU/MSS/ICMP Packet Too Big, split-horizon DNS, TCP connect/retransmission, TLS, and HTTP/gRPC errors.
9. Run bounded probes and read-only commands on Linux/routers or appropriate cloud telemetry.
10. Write reproducible reports containing hypotheses, evidence, confidence levels, owners, and post-approved-change verification.

## 2. Three-Layer Hybrid Network Topology

```mermaid
flowchart LR
    subgraph A["Site A"]
      C["Client 10.10.20.15<br/>apps subnet 10.10.20.0/24"] --> GA["CPE / VPN Gateway A"]
    end
    subgraph B["Site B / Cloud"]
      GB["CPE / VPN Gateway B"] --> S["Server 10.30.40.25<br/>server subnet 10.30.40.0/24"]
    end
    GA <--> |"Primary: private WAN / leased circuit"| GB
    GA <--> |"Backup: IPsec site-to-site over Internet"| GB
```

The private WAN may be leased Ethernet, MPLS L3VPN, cloud direct interconnect, or SD-WAN transport. Backup Internet may be a **pre-built IPsec VPN**, an on-demand tunnel spun up when primary fails, or **direct Internet egress** for selected apps. “Switched to Internet” **does not necessarily mean traffic remains encrypted**; verify the intended architecture and trust boundaries.

| Layer | Commonly observed state | What is **not yet** proven |
| --- | --- | --- |
| Client LAN | Link UP, gateway ARP/ND OK | Route exists to remote subnet |
| Private circuit | CE/PE interface UP, carrier/provider status | Carrier does not equal end-to-end reachability |
| Internet transport | Route to peer public IP exists | Bidirectional UDP 500/4500/ESP is permitted |
| IKE control | IKE SA established | CHILD SA with right selectors and payload exists |
| IPsec data | CHILD SA active, encrypt/decrypt counters | App request matched the SA |
| Routing | BGP Established, static route exists | Route was **selected by FIB**, right VRF/source |
| Policy/state | Firewall allow, NAT/conntrack entry | Reply reached client/app cleanly |
| Application | TCP/TLS/HTTP response | Business request valid, not just HTTP status |

**VPN tunnel UP** and **BGP Established** are only two components, not end-to-end health checks for every prefix/port.

## 3. Traffic Matrix and First Questions

An “intermittent VPN” issue may affect only a new subnet, one protocol, or one direction. Record at minimum:

| Attribute | Example | Diagnostic impact |
| --- | --- | --- |
| Source IP/subnet | `10.10.20.15/24` | Route/PBR, IPsec selectors, firewall |
| Destination IP/subnet | `10.30.40.25/24` | Longest-prefix match, remote return |
| Hostname | `orders.corp.example` | Split-horizon DNS may return public IP |
| Protocol | TCP/443 | TCP/TLS differs from ICMP health probes |
| Source zone/VRF | `apps-vrf` | Table differs from default route lookup |
| Expected active path | Private circuit | Compare against real pre-outage path |
| Backup path | IPsec VTI over ISP | Are routes, SA, NAT-T, firewalls ready? |
| Return direction | B→A to `10.10.20.15` | Stateful firewalls/NAT and asymmetry |
| Test time | UTC and local offset | Align BGP/BFD/IKE logs and app |
| Session age | New TCP vs. long-lived | Failover may drop only old flows |

Clarify: A→B or B→A? One subnet or many? New connections only or existing too? DNS, TCP, TLS, or HTTP failing? Only post-failover or earlier? Never scan whole CIDRs/ports to answer; use existing metrics/logs and a single authorized probe.

## 4. From Source to Backend: The Boundaries

```text
Client socket / DNS
  → LAN A: ARP/ND, default gateway, VLAN, ACL
  → Gateway A: ingress, source VRF, FIB + policy route
    → Primary private circuit                    ┐
    → Backup: IPsec encrypt + WAN ESP/UDP4500    ├→ Gateway B
                                                  ┘
  → Gateway B: decrypted packet / private interface ingress
  → routing, firewall, optional NAT
  → LAN B, backend TCP/TLS/HTTP
  ← reverse route/security state/return transport back to A
```

If pre-encryption capture at A shows SYN while backend B sees nothing, separate: selector/SA, encrypt counter, WAN departure, WAN arrival, decryption, remote FIB/ACL. **Missing packets in one pcap** may mean wrong filter, traffic using another interface, or capture drops — not proof packets vanished on the Internet.

## 5. How Private Circuits Differ from Site-to-Site VPNs

A **private circuit** usually provides carrier-managed transport (L1, L2, or L3). Interface `UP` reflects only local carrier status; CE–PE BGP sessions, MPLS labels, provider VRFs, cloud interconnect attachments, or cross-connects behind it can fail. **Private does not automatically mean encrypted.**

**Site-to-site IPsec** establishes security associations between VPN peers. IKEv2 typically uses UDP/500 for setup and may float to UDP/4500 under NAT traversal; ESP data uses **IP protocol 50** (not TCP/UDP port) or **ESP encapsulated inside UDP/4500** under NAT-T. Inside the tunnel, inner source/destination IPs differ from outer peer public IPs.

**Backup Internet** also requires attention to public peer reachability, ISP NAT/firewalls, public peer DNS if using FQDNs, path MTU/fragmentation, and return traffic. Pinging the public peer does not confirm ESP/NAT-T will pass.

## 6. Separating Underlay and Overlay with Two Route Lookups

In a route-based setup, gateway A needs:

- Route to **public peer B** `198.51.100.2` via **ISP WAN** outside the tunnel.
- Route to **private backend B** `10.30.40.25` via **private circuit or tunnel** per policy/VRF.

```bash
# Read-only example on an authorized Linux gateway; interfaces/addresses illustrative.
ip -br link
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 198.51.100.2
ip -4 route get 10.30.40.25 from 10.10.20.15
```

`ip route get` simulates a lookup; it emits no packets and checks neither ACLs/xfrm nor NAT. If the host uses VRFs, fwmarks, or ingress-interface policy rules, a host-local lookup output **is not equivalent to forwarded traffic**. Inspect effective tables, sources, input interfaces/marks, and policy owners.

**Severe trap:** after failover, the route to the **public peer** gets learned over the tunnel itself (recursive loop). VPN SAs can stay “UP” for a few seconds while keepalives/rekeys gradually fail. Check underlay escape routes before editing crypto proposals.

## 7. Route-Based VPN vs. Policy-Based VPN

| Trait | Route-based IPsec | Policy-based IPsec |
| --- | --- | --- |
| Traffic selection | Route/PBR/VRF to VTI/XFRM/tunnel interface + SA binding | Security Policy Database (SPD) selectors and routing |
| Multiple prefixes | BGP/static routes across tunnel | Corresponding traffic selectors/child policies |
| Common fault | Route enters VTI yet SA/underlay/return mismatches | New subnet missing from TSi/TSr or SPD bypass |
| Traces | VTI/XFRM interface stats, route tables, and SA stats | SPD policies, SA selectors, counters |
| Trap | VTI RX/TX rising does not prove peer decrypted | Right route does not prove selector match |

Some vendors combine both styles; XFRM interfaces can match by interface ID/marks, routes, and SAs across multiple criteria. Do not rigidly assume “having a tunnel interface means traffic selectors don’t matter”.

## 8. IKE SA, CHILD SA, and Per-Direction Packet Counters

| Component | Interpretation | Does not prove by itself |
| --- | --- | --- |
| IKE SA | Peers negotiated control/authentication channel | Data-plane SA for the subnet/port pair |
| CHILD SA | ESP security associations for data selectors | Application flow matched |
| Traffic selectors | TSi/TSr protected address/protocol ranges | FIB/ACL chose the right path |
| Inbound/outbound SPI | Identifies SA per direction | Old/new flows survive rekeying |
| Encrypted packets/bytes | Packets entered SA encryption | Remote side received them |
| Decrypted packets/bytes | ESP decrypted/accepted by peer | Backend app received them |
| Replay/ICV failures | ESP protection checks flagged errors | ISP is the sole cause |
| Lifetime/rekey/DPD | State/control events | Continuity of all TCP connections |

Example: A `outbound encrypted +120`, B `inbound decrypted +119` in the same 30-second window is insufficient to conclude **one specific request** lost a packet, because counters mix background traffic, clock/epoch differences, ESP keepalives, or drops before/after counters. You need inner 5-tuples, SPIs, windows, packet traces/sequences, and accounting semantics.

## 9. IKEv2 Logs: Failing in Handshake or Data?

IKEv2 commonly has `IKE_SA_INIT`, `IKE_AUTH`, and then `CREATE_CHILD_SA` for rekeys/additional children; `INFORMATIONAL` carries liveness/delete messages. Do not confuse “phase 1/phase 2” terms from some IKEv1 docs with every exact IKEv2 exchange.

| Log event | Priority hypothesis | Next check |
| --- | --- | --- |
| `IKE_SA_INIT retransmit` | Peer/UDP 500/4500 underlay unresponsive | WAN capture on both peers, return NAT/firewall |
| `NO_PROPOSAL_CHOSEN` | No compatible crypto suite/proposal | Approved proposal sets, version, control policy |
| `AUTHENTICATION_FAILED` | Identity/PSK/certificate/trust mismatch | Peer IDs, cert chain/time/trust, **never dump secrets** |
| `TS_UNACCEPTABLE` | Incompatible traffic selectors | Local/remote CIDR/TSi/TSr, NAT order |
| `CHILD_SA established` | Data SA created | Counters for target traffic and routes |
| `DPD timeout` | Peer liveness replies not returning | Underlay, peer CPU, NAT idle/state, both-side logs |
| `Rekey collisions`/temporary duplicate | Unsynchronized peer transitions | SA SPI/timestamps, rate/retransmits, vendor behavior |

One peer logging authentication failures while the other logs timeouts: compare logs **in aligned UTC**, peer IP:port, and packet arrivals before altering proposals. If UDP 500/4500 never reaches B, changing PSKs has no basis.

## 10. ESP/NAT-T: UDP 4500 Is Not the Entire Tunnel

Normally IKE uses UDP/500 and/or UDP/4500, raw ESP uses IP protocol 50; with NAT traversal, ESP is encapsulated in UDP/4500. Do not assume IPsec tunnels use only UDP/4500, nor assume every UDP/4500 packet is ESP data (IKE/keepalives share it).

```bash
# Only when authorized to capture WAN headers, max 60 packets / 15 seconds.
# Filter covers raw ESP, IKE, and NAT-T; cannot inspect inner payloads.
sudo timeout -s INT 15s tcpdump -i wan0 -nn -s 160 -c 60 \
  'host 198.51.100.2 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Some environments use IPv6 public peers where `ip proto 50` is IPv4-specific; use an appropriate IPv6 protocol filter and verify tool version. On managed cloud VPN gateways, you may **not be able to capture right at tunnel termination**; rely on provider CloudWatch/diagnostic logs/telemetry and captures at EC2/VNet/vNICs rather than fabricating “ESP decrypted” solely from tunnel status.

**Never record raw pcaps holding secrets/PII or leak peer identities**; capture headers/metadata per authorization and inspect collector `dropped by kernel` stats before using absence as evidence.

## 11. Inspecting IPsec on Linux: Read Metadata Without Exposing Keys

If the gateway uses **strongSwan** with `swanctl` and you have monitoring rights, get an SA summary:

```bash
# Command availability depends on strongSwan version, VICI permissions, and host.
swanctl --list-sas
swanctl --list-conns

# List Linux XFRM policies; filter output per permissions.
ip xfrm policy
```

Inspect: local/remote identity, IKE SA status, CHILD SA names, outbound/inbound SPIs, selectors, creation/rekey timestamps, and byte/packet counters if output by the tool. **Do not run `swanctl --terminate` or `--initiate` to “refresh” a tunnel**, as that alters state and drops connections. `swanctl --list-conns` can also expose peer/identity and sensitive configs; share only redacted copies.

**Special warning on `ip xfrm state` and full config dumps:** some Linux XFRM outputs can reveal **cryptographic key material** or sensitive SA data depending on kernel/tool. Never dump full `ip xfrm state`/`setkey -D` onto shared screens, tickets, or public logs; prefer safe summaries from the gateway/VPN management CLI or have owners extract **key-redacted SPIs/selectors/counters**. Never share PSKs, private keys, auth secrets, or certificate private keys to explain a log.

### 11.1. Network Appliances and Cloud Managed VPNs

On commercial firewalls, SD-WAN edges, and cloud VPNs, command names differ. Collect **equivalent fields** rather than assuming one universal CLI:

| Telemetry source | Minimum fields |
| --- | --- |
| VPN peer status | Peer identity/public IP, IKE version, local/remote interface, current SA |
| IKE negotiation logs | Exchanges, outcomes, auth/TS errors, DPD/rekey timestamps |
| CHILD SA stats | Inner selectors, SPI directions, encrypted/decrypted bytes/packets/errors |
| Gateway route/FIB | Active path, preferred next hop, VRF, BGP state, policy route |
| Cloud gateway | Tunnel up/down, BGP advertised/received routes, metrics/logs, effective VPC/VNet route tables |
| Firewall/NAT | Matching policy, translation tuples, allow/drop reason, conntrack state |
| Circuit/provider | CE–PE neighbor, service attachment/virtual interface, route advertisements, physical errors |

If a managed cloud omits per-packet decrypted counters, record **NOT AVAILABLE** instead of assuming 0. Cloud dashboards refresh at intervals and lag behind events; align timestamps rather than treating a post-incident screenshot as complete history.

## 12. DPD, Rekey, and “Tunnel UP” When Only One Direction Works

**Dead Peer Detection (DPD)** and liveness exchanges detect unresponsive peers according to the active IKE mechanism. Yet between checks, a WAN can drop **shorter than the timer**, NAT/firewall state can expire, or a peer can hit high CPU; data flows time out while the UI still shows the IKE SA established.

**Rekeying** creates/rotates SAs near lifetime or byte/packet limits. Valid overlapping old/new SPIs may coexist; if peers desynchronize or replay windows, NAT mappings, or policies skew, some flows fail right at rekey. **Do not conclude rekey caused the failure just because timestamps fall in the same hour**; match SA counters, accepted/rejected SPIs, and packet directions.

### 12.1. Timeline to Construct

```text
09:00:00Z  Primary private WAN route healthy
09:03:10Z  ISP jitter/packet loss begins
09:03:12Z  BFD/down or SLA threshold crossed
09:03:13Z  Route to subnet B moves to IPsec VTI
09:03:14Z  IKE SA still established, CHILD SA rekey in progress
09:03:15Z  Site A encrypt counter rises
09:03:16Z  Site B decrypt counter remains unchanged (if same SA/window)
09:03:22Z  New TCP SYN times out; old sessions retransmit
09:03:25Z  UDP4500 received on B WAN, decrypt errors logged
```

This is **hypothetical data**, not a real system's conclusion. The timeline separates **detection → route flip → SA/data → app impact**, rather than lumping it into “VPN down for 15 seconds”. If peer clocks differ, note offsets/confidence; never claim 1 ms deltas from unsynchronized clocks.

## 13. Traffic Selectors: Right Tunnel, Missing One Subnet

Suppose A has `10.10.0.0/16` and B has `10.30.0.0/16`. After adding app subnet `10.11.50.0/24` at Site A, routing sends traffic to the tunnel, yet **policy-based IPsec selectors** still list only `10.10.0.0/16`. Result: one subnet stays healthy while the new subnet fails. In some route-based deployments, selectors are broad while **firewalls, route tables, and remote accepted prefixes** still restrict it.

### 13.1. Compare Both Ends

```text
Site A:
  local protected ranges: 10.10.0.0/16
  remote protected ranges: 10.30.0.0/16

Site B:
  local protected ranges: 10.30.0.0/16
  remote protected ranges: 10.10.0.0/16

New source subnet:
  10.11.50.0/24  ← not covered in this example
```

**Diagnostic priority:** does FIB pick the tunnel? Do packets reach the gateway? Does selector match/outbound SA counter rise? Does peer B receive/decrypt? Does remote ACL permit the new source? Does B's return path to `10.11.50.0/24` have a route/BGP advertisement? A “local proxy ID” mismatch or `TS_UNACCEPTABLE` in IKE logs can be a clue, yet verify real data-plane configs.

Never widen selectors to `0.0.0.0/0` in production: it can drag unintended traffic into the VPN, create routing blackholes, break segmentation, or violate provider contracts. CIDR/TS edits require synchronized owner approval at both peers.

## 14. BGP Routing Over Private Circuits or Tunnels

BGP exchanges prefixes across CE–PE, two sites over a tunnel, or cloud gateways. **Established** tells only that the BGP session reached that state, not that apps have reachability:

- Is the desired prefix **advertised/received**?
- Was it filtered by a prefix-list/route-map/community?
- Did it enter **Loc-RIB** and win **best path**?
- Was it installed in the **FIB** (may fail due to administrative distance, recursion, unreachable next hop)?
- Is it in the right **VRF**, source policy, and IP family?
- Is the BGP neighbor over the private circuit or the backup tunnel? Are sessions confused?
- Does peer B receive the **return prefix** to the source subnet?

### 14.1. Read-Only Commands on a Linux FRR Router (If Present)

```bash
# vtysh/FRRouting commands depend on version/build; run within permissions.
vtysh -c 'show bgp summary'
vtysh -c 'show bgp ipv4 unicast'
vtysh -c 'show ip route 10.30.40.25'
vtysh -c 'show bgp ipv4 unicast 10.30.40.0/24'

# Kernel FIB and policy routing on the corresponding host:
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.30.40.25 from 10.10.20.15
```

If using BIRD, Juniper, Cisco, cloud BGP status, or another vendor CLI, gather **equivalent fields** rather than forcing `vtysh`. Never run `clear bgp ...` or edit neighbor attributes to “re-establish”; that can flap the whole site.

### 14.2. BGP-Preferred Private Path: Must Verify Attributes

Attributes such as **local preference, AS path, MED, weight/vendor metrics, communities**, or route distance can participate in policy; **there is no single selection order across all vendors**. A withdrawn private route can leave a static route with lower administrative distance installed in the FIB, keeping the backup BGP Established and fully advertised while data traffic **never moves to the VPN**.

**Do not assume** “if backup BGP is Established, traffic already failed over”. Check route lookup/FIB on the exact edge router and policy/VRF of the **real flow**.

## 15. BFD, SLA Probes, and Fault Detection

BFD and health probes shorten failure detection time, yet each check has a **scope**:

| Health signal | Actually measures | Does not rule out |
| --- | --- | --- |
| Physical carrier | Local link | Provider core blackhole |
| BFD session | Bidirectional forwarding to BFD peer over configured path | Wrong app prefix/ACL/NAT |
| BGP Established | BGP TCP session/keepalives | Data-path MTU, forwarding, different FIB |
| ICMP gateway ping | ICMP reachability to test IP | Blocked TCP/443 or different tunnel selector |
| IPsec DPD | IKE peer liveness | Data selector/replay/decrypt failures |
| SD-WAN SLA | Latency/loss/jitter to probe target on path | Actual app path/sources differing from probe |
| HTTPS synthetic check | HTTP request to specific target/path | Other endpoints/subnets or payload sizes |

If only ICMP from a router management IP measures private link quality, failover may **never trigger** when an application subnet hits an ACL/route blackhole. The opposite also happens: rate-limited health probes trigger false failovers even while app traffic is healthy. Verify **probe source interface/VRF, destination, protocol/size/rate, thresholds, and hold-down timers** before adjusting.

## 16. Static Routes, Administrative Distance, and Route Tracking

An architecture might use a preferred static route over private CE and a floating static route over VTI instead of BGP. When the private interface stays `UP` yet the provider stops forwarding traffic, static routes **do not withdraw automatically** without tracking/BFD/SLA. The backup route stays unused even with the VPN tunnel UP.

```text
Example route intents (NOT literal commands):
  To 10.30.40.0/24:
    private next-hop with preference 10 and link monitor
    VPN next-hop with preference 100
```

Preference numbers and semantics vary by OS/vendor. Check tracking object config, probe state, effective FIB/VRF, and route-change logs. **Never** edit live administrative distances/metrics just to watch backup work; shifting traffic causes flaps, duplicate flows, or asymmetric routing.

## 17. PBR, VRF, and Multi-WAN: Default Is Not Enough

Policy-based routing can choose paths by source prefix, port, DSCP, fwmark, ingress interface, tenant VRF, application group, or SD-WAN SLA class. The `main` route table on a Linux host does not show which path forwarded traffic from an application subnet takes.

### 17.1. Observing the Exact Context

```bash
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -4 route get 198.51.100.2

# If host uses VRF and command is supported:
ip -d link show type vrf
```

`ip route get ... from ...` remains a **lookup simulation**, not testing all firewall marks/ingress policies or NAT translations. If live packets are mangled/marked by a firewall, use authorized logs/counters/read-only traces. Never add routes/`ip rule` entries to make output “look right”.

### 17.2. Example Investigating a Wrong Post-Failover Path

Source subnet `10.10.20.0/24` is steered to VPN by PBR, yet source `10.10.30.0/24` still selects private CE due to an older rule. Synthetic monitoring originating from the gateway management IP sees healthy VPN, while app subnet `10.10.30.0/24` times out. **Root cause** may lie in policy match/scope rather than a down SA. Compare per-source routes/FIB, selectors, and packet paths.

## 18. Forward and Return: Route Asymmetry and Stateful Firewalls

Even when A→B succeeds over IPsec, replies B→A may take a “half-alive” private circuit because **B has not failed over** or prefers another route. With **stateful firewalls/NAT/IPsec policies**, replies arriving on a different path may miss session state and drop. A network can intentionally permit asymmetric routing if designed controls support it; **asymmetry is not automatically a bug**.

```mermaid
flowchart LR
    A["A subnet 10.10.20.0/24"] -->|"SYN via VPN"| B["B subnet 10.30.40.0/24"]
    B -.->|"SYN-ACK via private link (unexpected)"| A
```

Verify:

1. A's FIB/PBR from `10.10.20.15` to `10.30.40.25`.
2. B's FIB/PBR from `10.30.40.25` to `10.10.20.15`.
3. Does Source NAT on A or B change the reply destination?
4. On which gateway/path does firewall session/conntrack state reside?
5. Does uRPF/anti-spoofing block return ingress?
6. Did the real backend emit SYN-ACK/UDP responses, and did the peer receive them?

A capture on A's tunnel missing SYN-ACK does not prove the backend failed to reply; capture **backend egress, gateway B, and the private return interface** when authorized.

## 19. Failover Does Not Guarantee Continuity of TCP Sessions

When switching from private link to backup VPN:

- Source IP/NAT public IP may change.
- Remote-visible TCP 5-tuple may differ; the server does not recognize the old stream.
- Conntrack/firewall session state may exist only on the old path.
- IPsec SA/tunnel selectors may change and need updating.
- PMTU may shrink due to ESP/UDP encapsulation overhead.
- BGP/SD-WAN convergence can cause packet loss/reordering, triggering app retries/deadlines.

**New connections** may succeed while existing long-lived gRPC/DB connections reset. Conversely, existing TCP can survive path shifts if 5-tuple and state/routes stay intact while new connections fail due to new policies/selectors — never generalize from one test type.

### 19.1. Controlling Old vs. New Sessions

| Test | Meaning | Does not prove |
| --- | --- | --- |
| Existing TCP stream | Continuity/retransmission across failover | New handshake permitted |
| New TCP SYN | Route/SA/NAT/policy for new flows | Long-lived gRPC survived |
| DNS lookup | Name → IP/path resolver | TCP/TLS route healthy |
| Small HTTPS GET | End-to-end for one request/size | Large transfers/UDP work |
| UDP sequence probe | Packet delivery/ordering/loss in test | Equivalent TCP outcome |

Record session age, source/peer IP:port, TCP SEQ/ACK/retransmits/RST/FIN, app exit codes, and server logs. **Never force failover by shutting down a link** without maintenance approval and rollback.

## 20. Failback: Private Circuit Returning Can Cause a Second Outage

Private link recovery can trigger:

- BGP route advertisements/local preference/track objects switching back to primary.
- SD-WAN SLA stabilizing after hold-down (or flapping if thresholds are too tight).
- Existing VPN NAT/conntrack sessions remaining active while new private routes split the path.
- Site A switching routes before Site B, creating brief asymmetry.
- Persistent app sessions reusing the old tunnel while new flows take the private link.

**Separate failover and failback timelines.** If failures happen only when the private link “recovers”, investigate route flapping/preemption, hold-down, bilateral preference, session draining, and cloud route propagation. Never shorten hold-downs to “fail back faster” by guesswork; that turns an unstable link into route oscillation.

## 21. NAT Between Sites and Internet: Source Identity Can Change

NAT locations vary:

- **Underlay NAT:** ISP/CGNAT/cloud public NAT rewrites UDP/500/4500 IP:port for IPsec peers; NAT-T handles ESP encapsulation.
- **Inner traffic NAT:** a site SNATs/DNATs internal subnets to avoid **overlapping CIDRs** or satisfy security policy.
- **Direct Internet egress NAT:** uses a completely different public IP outside VPN (proxy/WAF/corporate egress).
- **Gateway/service NAT:** backend LBs/proxies rewrite TCP source/destination, affecting return routes.

### 21.1. Pre/Post-NAT Address Pairs

```text
Before inner NAT at A:
  src 10.10.20.15:51422 → dst 10.30.40.25:443

After optional policy SNAT at A:
  src 172.31.20.15:51422 → dst 10.30.40.25:443

ESP transport peer headers:
  outer src 192.0.2.1 → dst 198.51.100.2
  or UDP4500 with translated public port after NAT-T
```

Subnet `172.31.20.0/24` is an example. Because IPsec policy selectors match **pre- or post-NAT** depending on platform/hooks, source NAT can break SA matching or return routing. **Never assume NAT/IPsec ordering is uniform across vendors**; inspect actual policy order and boundary captures.

### 21.2. Do Not Infer from Global Port/Policy Counters

PAT may preserve or change source ports; inner 5-tuple pcaps and outer UDP 4500 tuples do not map 1:1 when multiple flows share a tunnel. Combine timestamps, SPIs, SA counters, and app IDs; never equate one UDP 4500 packet with one HTTP request.

## 22. Firewalls/ACLs Across Four Layers Can Differ

| Policy layer | Matched traffic | Pitfalls |
| --- | --- | --- |
| LAN A egress | Inner source/destination subnet, TCP/443 | Health probes from gateway bypass policy |
| WAN A underlay | VPN public peer, UDP 500/4500/ESP | Allows IKE yet blocks ESP data |
| VPN decrypted LAN B | Inner post-NAT source, backend port | CHILD SA active yet decrypted packets dropped |
| Backend/host firewall | TCP listener, host INPUT/OUTPUT/FORWARD, TLS gateway | Gateway ping OK does not mean app allowed |

**An ACCEPT in one ACL/chain does not prove end-to-end.** Peer B firewalls, cloud SG/NACL, WAFs, host firewalls, or the return direction may still block it. Record exact rule/policy ID, interface/zone/VRF, direction, address/port, pre/post counters, and test timestamps.

### 22.1. Read-Only Commands When Authorized

```bash
# Linux nftables-managed gateway:
sudo -n nft -a list ruleset

# Only if iptables backend is used:
sudo -n iptables -S
sudo -n iptables -t nat -S

# Filter the exact flow in platform logs/counters.
```

Never run `iptables -F`, `nft flush ruleset`, disable UFW/firewalld, or insert allow-all; those impact other tenants and hide real route/SA bugs. If lacking read rights, record “firewall evidence unavailable” and ask the owner for matched rule logs.

## 23. Conntrack and IPsec State Are Two Different Types

**Conntrack** tracks flow/NAT/firewall state, whereas **IPsec SAs** manage encryption/decryption and selectors. One SA can protect thousands of flows; a conntrack entry resetting/reusing after failover does not mean the SA failed.

```bash
# Read-only when tools and privileges are granted:
sudo -n conntrack -S
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# View only a specific flow rather than dumping the entire table:
sudo -n conntrack -L -p tcp --orig-src 10.10.20.15
```

`nf_conntrack_count` is a gauge and `max` is a limit; low counts at two snapshots never prove “never full”. `insert_failed`/drop counters must match the same node/counter epoch and reflect background traffic. Never flush conntrack, as it cuts active gateway connections.

**Distinguish edge hooks:** stateful firewalls inspect post-decrypt/pre-encrypt traffic at different hooks than IPsec devices; cleanly decrypted return packets can still be dropped by the firewall, and permitted flows may still fail encryption. Check counters at the exact stage.

## 24. Split-Horizon DNS and Private Endpoints Choosing the Wrong Path

Name `orders.corp.example` may return:

- **Private A record** `10.30.40.25` via on-prem resolver for private/VPN paths.
- **Public A record** `203.0.113.25` via public resolver for WAF/Internet ingress.
- **AAAA record** for an IPv6 path potentially unsupported by VPN/routes.

Upon failover, a client's DNS server/path/search domain may shift (VPN DNS split, forwarding resolver, cloud private zone), yielding a **different target IP**. Then the same domain and HTTP endpoint **no longer traverse the circuit/tunnel**.

### 24.1. Read-Only Controls and Bounded Connection Tests

```bash
# Authorized client source; command availability varies by Linux OS.
getent ahosts orders.corp.example
ip -4 route get 10.30.40.25

# Authorized read-only GET test:
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

`http_code=000`/nonzero curl exit means no HTTP status received, not HTTP 500. `time_*` are cumulative timestamps, not addends summing to total. If testing a specific IP in lab while keeping hostname/SNI/cert validation, `curl --resolve orders.corp.example:443:10.30.40.25` preserves TLS verification yet **alters DNS/routing**, which must be noted; never use `-k` to skip TLS verification and call it a pass.

**Host DNS working while app DNS fails** can reflect different resolvers/namespaces/VPN DNS domains. Always record the actual resolved peer of the request before blaming the tunnel.

## 25. MTU/MSS/PMTUD: Small Packets Pass, Large Transfers Stall

IPsec ESP, UDP/4500 NAT-T, plus VXLAN/SD-WAN overlays add **encapsulation overhead**. Inner IP path MTU becomes smaller than physical WAN MTU. When TCP SYN/ACK and small GETs succeed yet large TLS records/HTTP bodies retransmit, suspect a **Path MTU Discovery (PMTUD) black hole** rather than concluding “random ISP packet loss”.

| Symptom | Where to look | Why |
| --- | --- | --- |
| TCP handshake OK, large response stalls | TCP MSS/segment size, retransmits, ICMP errors | Packets exceed effective tunnel MTU |
| IPv4 DF packet fails to pass | ICMP Destination Unreachable Type 3 Code 4 (Fragmentation Needed) | Router needs to inform sender of MTU |
| IPv6 packet too large | ICMPv6 Packet Too Big Type 2 | IPv6 routers do not fragment forwarded packets |
| UDP video/QUIC fails by size | Datagram size, path probes, UDP fragmentation behavior | App/protocol PMTU handling differs from TCP |
| Works over private link, stalls over IPsec backup | Tunnel overhead, WAN MTU, MSS clamp | Effective MTU drops after failover |

### 25.1. Read-Only Interface MTU and Routes

```bash
ip -d link show
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -6 route show table all
ss -tin
```

`ss -tin` shows retransmissions and socket RTT/MSS/cwnd, yet cannot by default inspect remote processes in other namespaces. `tracepath` can probe path PMTU, though ICMP filtering may leave gaps; never treat missing replies as proof of a black hole.

When authorized to run **one small lab probe**:

```bash
# Linux IPv4 DF example; never flood, size must be approved.
ping -c 2 -W 1 -M do -s 1360 10.30.40.25
```

`-s` sets ICMP payload length, not total IP packet MTU; headers and encapsulation must be added separately, and endpoints may drop ping. Never apply one fixed MSS/MTU across all devices. Once PMTU is proven faulty, owners review tunnel MTU/MSS clamping, ICMP policy, and routing with change control and rollback.

## 26. Link Quality: Loss, Latency, Jitter, Throughput

A tunnel can have a **stable control plane** yet fail application quality needs:

- Packet loss or microbursts causing TCP retransmits/tail latency.
- Jitter hurting UDP voice/RTP or interactive RPCs.
- High RTT/queueing causing timeouts without packet drops.
- Low private link bandwidth or backup Internet congestion/ISP shaping.
- Tunnel crypto CPU, NIC offload, or gateway interrupt/queue bottlenecks.
- ECMP/flow hashing putting **some flows** onto a degraded path while others stay fine.

### 26.1. Why One `ping` Does Not Represent the Application

`ping` tests ICMP echo (if permitted), usually differing in destination/VRF/DSCP/size/port/route from the app. Firewalls often rate-limit ICMP. 0% ping loss alongside HTTPS 504 can still mask TCP packet loss, TLS failure, route mismatch, slow backend, or HTTP proxy timeouts.

### 26.2. Metric Groups to Correlate

| Layer | Metric | Question to ask |
| --- | --- | --- |
| WAN physical | `rx/tx_errors`, CRC, drops, discards | Are there L1/L2 physical errors? |
| Tunnel/SA | encrypt/decrypt packets, replay/ICV, rekey | Did packets encrypt/decrypt in the right direction? |
| Link/SLA | RTT/loss/jitter per probe scope | Matches app flow/source/DSCP? |
| Linux qdisc | backlog, drops, overlimits | Queueing under load, counter epoch? |
| TCP | Retrans, SYN retrans, RTT, RTO, resets | Which packets dropped — outbound or ACK? |
| App/HTTP | DNS/connect/TLS/TTFB/total, 5xx, gRPC deadlines | Delay at transport or backend? |

Never add drops across qdisc, NIC, IPsec, and app into a “total packet loss” figure: counters overlap or measure different stages. `iperf3` throughput tests can saturate backup Internet; run only with approval and bounded bitrate/duration, preferring passive counters first.

## 27. TCP/TLS/HTTP: Isolate After Verifying Routes and IPsec

Inner packets reaching Server B does not guarantee app success. Check layers:

| Failure point | Symptom | Evidence |
| --- | --- | --- |
| DNS | Name lookup fails or returns public IP instead of private | Resolver logs, A/AAAA answers, source DNS view |
| IP route/selector | `Network unreachable` or SYN misses SA | FIB/PBR, traffic selector, encrypt counter |
| TCP handshake | SYN retransmits, no SYN-ACK | Two-end pcap, firewall/NAT/return path |
| TCP established | Data retransmits/RST | TCP SEQ/ACK, MTU, queues/policy, app close |
| TLS/mTLS | Certificate/SNI/trust/handshake error | Client TLS alerts, gateway/app logs, clock/cert metadata |
| HTTP/gRPC | 403/404/502/503/504, deadlines | Request ID, proxy/backend spans/status source |

**Do not use HTTP 5xx as proof of “VPN packet loss”.** HTTP 504 can occur when a proxy connected to the backend yet the backend DB was slow, unrelated to failover. If the app reports only TLS errors, never rotate VPN keys before checking TLS certificates/SNI/trust chains.

### 27.1. Bounded Client GET

```bash
# Read-only owner-approved GET; never log auth tokens.
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

Proxy variables `HTTPS_PROXY`/`NO_PROXY` can steer tests **through a proxy** instead of the VPN. Never set `--noproxy '*'` in production to bypass policy; document proxy environment and use authorized paths. gRPC/mTLS requires compatible clients recording gRPC status/trailers — a plain `curl` GET does not represent all protocols.

## 28. Two-Ended Packet Capture: Inner vs. Outer Packets

To prove packets traversed IPsec, separate:

1. **Inner pre-encryption:** source packet `10.10.20.15:51422→10.30.40.25:443`.
2. **Outer encrypted transport:** peer A public IP `192.0.2.1`→B `198.51.100.2` over ESP or UDP/4500.
3. **Inner post-decryption:** packet `10.10.20.15:51422→10.30.40.25:443` at gateway B (or translated source if inner NAT).
4. **Remote backend ingress/egress:** SYN, SYN-ACK, TLS bytes, response.
5. **Return symmetric or intentionally asymmetric:** packet sent over private link or tunnel, with matching NAT/conntrack.

```mermaid
flowchart LR
    I["A inner src 10.10.20.15<br/>dst 10.30.40.25"] --> E["A encrypt / ESP"]
    E --> W["Internet WAN<br/>outer 192.0.2.1→198.51.100.2"]
    W --> D["B decrypt"]
    D --> R["B inner route / firewall"]
    R --> S["Backend 10.30.40.25"]
    S -. "Return route must be checked separately" .-> I
```

**You cannot** read inner HTTP paths/statuses or TCP ACKs from an encrypted WAN ESP pcap; use inner/endpoint captures and counters. With TLS/mTLS inside IPsec, inner pcaps still **cannot decrypt HTTP** without lawful keys; app/proxy logs are better sources.

### 28.1. Illustrative Commands, Only with Real Interfaces and Permissions

```bash
# LAN/vti capture must use the real interface carrying inner packets.
sudo timeout -s INT 15s tcpdump -i lan0 -nn -s 160 -c 60 \
  'host 10.10.20.15 and host 10.30.40.25 and tcp port 443'

# WAN outer capture, both UDP 500/4500 and raw ESP.
sudo timeout -s INT 15s tcpdump -i wan0 -nn -s 160 -c 60 \
  'host 198.51.100.2 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Capture **simultaneously** when correlating a single request; capturing three separate requests across three runs and treating them as one flow is wrong. Post-NAT filters may need translated addresses; if PAT alters `src port`, do not filter solely on the old port. Record timestamps, `dropped by kernel` stats, snaplen, interfaces, offloads, and UTC offsets. Never leave captures running unbounded in production.

## 29. A→B Drop Points: Inference Matrix

| A ingress | A encrypt | A WAN ESP | B WAN ESP | B decrypt | B LAN | Investigation direction |
| --- | --- | --- | --- | --- | --- | --- |
| No | — | — | — | — | — | Client LAN/source route/ACL before gateway |
| Yes | No | No | — | — | — | PBR/FIB, SPD/TS, pre-IPsec firewall |
| Yes | Yes | No | — | — | — | Tunnel output interface/underlay queue/policy/offload/capture |
| Yes | Yes | Yes | No | — | — | Internet/provider/peer public route/NAT ACL/capture |
| Yes | Yes | Yes | Yes | No | — | SA SPI/replay/ICV/TS/decrypt errors |
| Yes | Yes | Yes | Yes | Yes | No | B firewall/route/VRF/backend subnet |
| Yes | Yes | Yes | Yes | Yes | Yes | Backend listener/TCP/TLS/HTTP, check reply |

**Do not** treat “No” as absolute without proving capture coverage and matched flow/epoch counters. On managed cloud, unobserved points must be marked **UNKNOWN**, never guessed as “No”.

## 30. B→A Drop Points Are Equally Critical as Outbound

If app B gets SYN and sends SYN-ACK yet client A gets nothing, apply **the reverse logic**:

- Does B's route to **source A** pick the expected VPN/private path?
- Does B's IPsec outbound selector match the reply, and does B's encrypt counter rise?
- Does B WAN send ESP/UDP 4500, and does A WAN receive it?
- Does A decrypt cleanly, and does A's firewall/NAT/conntrack forward to the client?
- Is anti-spoof/`rp_filter`/ACL dropping replies arriving on a different interface?
- Is there an inbound NAT public IP/sticky session mismatch post-failover?

A ping from gateway B to gateway A can bypass app subnet selectors; prefer **the exact 5-tuple or equivalent authorized protocol**. If return uses private while outbound uses VPN, document the **asymmetry design** and check stateful behavior rather than assuming every network must route symmetrically.

## 31. Before/After Measurement: Counter Epochs and Same Objects

To compute deltas in a 10-second test, record identically:

- Gateway ID, device uptime, active HA member, interface name/ifindex.
- Private circuit identifier/VRF/BGP neighbor.
- IKE/CHILD SA identity, **outbound/inbound SPIs**, creation/rekey timestamps.
- SA encrypted/decrypted/replay/error counters (exact peer/SA).
- Route lookup/FIB for source→dest and dest→source.
- Firewall rule/session/conntrack counters (exact zone/flow).
- Client/app request ID, UTC timestamps, exit code, HTTP/TLS timings.

### 31.1. Never Subtract Across Resets/Rekeys

For instance, A's CHILD SA encrypted counter goes from 100,000 before the test to 4,000 after. The **SA likely rekeyed**, changing SPI/counter epoch — not “−96,000 packets”. Mark **delta invalid** whenever SA identity/SPI rotates; isolate each SA epoch or pull continuous time series with proven continuity.

Similarly, when HA failover shifts active gateway from A1 to A2, counters belong to a different **device/member** even if the tunnel endpoint public IP stays identical. Never subtract counters between two HA peers as one counter.

### 31.2. Gauges and Cumulative Counters Differ

`BGP prefixes received`, `conntrack_count`, active tunnels, and established TCP sockets are **snapshot gauges**. SA bytes/packets and retry/drop counters are **cumulative** per epoch. Two low gauge snapshots do not rule out an intermediate peak; never compute “new sessions created” by subtracting current session gauges.

## 32. HA Gateways, Cloud Attachments, and Tunnel Failover ≠ Route Failover

A cloud VPN may have **two tunnels** to two public peers, one private direct connection, and multiple route tables/VPC attachments. Tunnel A's SA may fail and B take over, yet:

- The VPC/VNet route table does not select the backup attachment.
- Prefix propagation/route priorities differ across subnets.
- A BGP session stays up over one tunnel while next-hop routes do not install.
- On-prem firewall permits only the old source CIDR.
- VPN gateway HA endpoint changes without updating NAT/return paths.

Record **attachment/tunnel ID, route table association, advertised/learned prefixes, active forwarding member**, not just Cloud VPN status “Available”. Cloud metrics have sampling/lag; concluding about 09:03:14 UTC requires timestamp-accurate data, not a console screenshot from 09:30 alone.

## 33. Isolating Route, ACL, SA, and App Faults with Small Controls

| Test A | Test B | Inspect first |
| --- | --- | --- |
| Public peer reachable | CHILD SA selectors/counters mismatch | IPsec control/policy, TS |
| Inner encrypted at A | B does not decrypt | ESP underlay, peer SPI/replay/auth |
| B decrypts request | B LAN sees nothing | B route/firewall/VRF |
| B backend gets SYN | A misses SYN-ACK | Return routing/NAT/state |
| Same-subnet ping OK | TCP/443 times out | TCP firewall/proxy/listener/TLS |
| IP literal OK | Hostname fails | Split-horizon DNS/AAAA/search domain |
| Small GET OK | Large transfer stalls | PMTU, MSS, queueing, backend body |
| New TCP works | Old TCP broken | Session/conntrack/NAT continuity |
| Private works | Internet backup broken | Backup underlay/SA/MTU/route/policy |
| A→B works | B→A fails | Different source/selector/firewall direction |

Do not compare **host router vs. client Pod** if source VRF, NAT, routes, or policies differ. A strong control test holds **source, destination, port, protocol, IP family, and time** constant as far as authorized, varying one factor intentionally.

## 34. Isolation Flowchart Along the Active Path

```mermaid
flowchart TD
  A["App A→B fails"] --> B{"DNS returns right IP / family?"}
  B -->|No| C["Resolver, split DNS, A/AAAA, proxy"]
  B -->|Yes| D{"FIB/PBR picks private or VPN as expected?"}
  D -->|No| E["BGP/static/PBR/VRF/track/route"]
  D -->|VPN| F{"CHILD SA & selectors cover flow?"}
  F -->|No| G["IKE/TS/SA/rekey/identity"]
  F -->|Yes| H{"A encrypts & WAN transports?"}
  H -->|No| I["A pre-IPsec policy/NAT/underlay"]
  H -->|Yes| J{"B WAN receives/decrypts?"}
  J -->|No| K["Internet/ESP/NAT-T or B SA/replay"]
  J -->|Yes| L{"B backend ingress/response?"}
  L -->|No| M["B FIB/ACL/NetworkPolicy/listener"]
  L -->|Yes| N{"Reply reaches A client?"}
  N -->|No| O["Return FIB/ACL/SA/NAT/conntrack"]
  N -->|Yes| P["TLS/HTTP/gRPC/app, per-request logs"]
  D -->|Private| Q{"B private ingress sees request?"}
  Q -->|No| R["Private CE–PE/BGP/provider L2/L3/ACL"]
  Q -->|Yes| L
```

The flowchart omits some details like ECMP, proxies, asymmetric/DSR, and hairpinning; **it never replaces packet/log evidence**. When any branch answers “No” only because read permissions are lacking, record **UNKNOWN** and ask the owner to collect that telemetry.

## 35. Scenario A — Private Circuit UP, Yet CE–PE Fails to Forward Prefix

**Symptom:** Gateway A shows private circuit interface `UP`; backup VPN IKE/CHILD SAs are ready. Client `10.10.20.15`→`10.30.40.25` times out, yet router A keeps choosing the private next hop.

**Hypothetical evidence:**

```text
09:03:00Z private WAN local interface: UP, tx_errors unchanged
09:03:10Z CE–PE BGP route to 10.30.40.0/24 still installed
09:03:12Z CPE ingress: SYN 10.10.20.15→10.30.40.25
09:03:12Z private WAN egress: SYN forwarded
09:03:12Z B private ingress: no SYN observed with coverage validated
09:03:15Z backup IPsec SA: UP but route preference unchanged
```

**Inference:** Suspected **provider private forwarding/control-route or circuit transport segment fault** between the two capture points, rather than the app refusing connections. Interface UP does not prove provider L3VPN is forwarding prefixes. Backup is not chosen because tracking/BGP routes never withdrew.

**Next steps:** Check CE/PE routes, BFD/SLA probe scope, and MPLS/VPN service events with the provider; compare packet counters/route tables at both ends for the same flow/time. Never shut down the private interface or force route failover before the owner checks state.

## 36. Scenario B — Backup BGP Established, Yet Old Static Route Wins in FIB

**Symptom:** Backup Internet tunnel BGP is `Established` and peer advertises `10.30.40.0/24`, yet clients still time out when the private circuit fails.

**Evidence:**

```text
BGP RIB:
  10.30.40.0/24 via tunnel0

Kernel FIB for client flow:
  10.30.40.0/24 via private-ce on wan-private
  origin: tracked/static route, still installed
```

**Inference:** **BGP control plane has the backup route, yet the forwarding plane does not pick it.** Static route/administrative distance/route tracking still prefers the private path, or PBR/VRF picks a different table.

**Next steps:** Capture route rules/FIB for the exact source/VRF, track object state, and route-change events; compare preference policy with design. Never edit live static metrics to “prove” it before understanding impact on other tenants/routes.

## 37. Scenario C — IKE SA UP, CHILD SA Misses Application Subnet

**Symptom:** VPN dashboard shows “Tunnel Up”; peer public UDP 500/4500 is reachable. Subnet `10.10.20.0/24` passes traffic while newly added `10.11.50.0/24` fails.

**Evidence:** IKE SA established, CHILD SA selectors cover only `10.10.0.0/16↔10.30.0.0/16`. Routing for `10.11.50.0/24` picks the VPN; packets from the new subnet hit the gateway yet matching encrypt counters never rise; negotiation logs show `TS_UNACCEPTABLE` for new proposals (hypothetical).

**Inference:** **Mismatch between traffic selectors/SPD and source subnet** is strongly indicated. Do not blame “ISP blocking ESP” when ESP was never generated for that packet.

**Next steps:** Compare TSi/TSr on both peers, pre/post-IPsec source NAT, actual protected subnets, and routes/firewalls. Changing selectors requires dual-owner approval and security review.

## 38. Scenario D — Route Picks VTI, Yet Outbound SA Does Not Encrypt

**Symptom:** Route lookup on A to `10.30.40.25` returns tunnel interface `vti0`. Client SYN appears on the gateway inner interface. A's `vti0 tx_packets` rises while matching CHILD SA encrypted packets stay flat.

**Inference:** **Interface counters do not prove ESP encryption.** Packets may be dropped post-VTI ingress due to SA mapping, XFRM interface ID/mark/selector mismatch, or policy/route recursion; verify exact SA/flow/counter identity first.

**Next steps:** Read-only interface route/mark/SA selector mappings, non-key-exposing kernel IPsec policy/drop diagnostics, and post-route firewall counters. If the platform offloads crypto, metrics may reside in separate ASIC/vendor counters; document observation limits.

## 39. Scenario E — ESP/UDP 4500 Leaves WAN A, Never Reaches WAN B

**Symptom:** IKE stays UP briefly while new data flows time out. A's outbound SA encrypted bytes rise on test. A WAN pcap sees UDP/4500 from `192.0.2.1` to `198.51.100.2`, while B WAN (verified peer/capture) sees nothing.

**Inference:** Suspect **intermediate underlay ISP/firewall/provider NAT/routing** or incomplete capture at B; do not rush to change SA proposals or app firewalls. “Seen on A WAN” does not guarantee packets reached the ISP; verify egress interface/driver/provider handoff if possible.

**Next steps:** Synchronize capture timestamps, inspect post-NAT public source/dest, TCP/UDP route to peer, ISP/edge ACL logs, and capture filters/snaplen/drop stats. Capture on the exact active WAN interface/tunnel, avoiding mixing background VPN flows.

## 40. Scenario F — UDP 500 Negotiation OK, ESP Data Blocked

**Symptom:** IKE peer authentication succeeds; CHILD SA exists. A WAN sends outbound raw ESP protocol 50, yet B WAN never sees it or B's firewall drops it. This topology **does not enable NAT-T**, and an intermediate device permits UDP/500 while blocking IP protocol 50.

**Inference:** **Allowing IKE ≠ allowing ESP data.** Likely an ACL/ISP disallowing raw ESP, not a wrong PSK. If the topology uses NAT-T, inspect UDP/4500 encapsulation instead of hunting for raw ESP.

**Next steps:** Read negotiated NAT detection/NAT-T mode, WAN packets, and exact firewall logs in both directions; network owner reviews policy/VPN design. Never insert wide-open rules or force NAT-T in production without checking vendor compatibility.

## 41. Scenario G — Peer B Decrypts Cleanly, Yet Backend Sees No SYN

**Symptom:** A's encrypt counter rises on test; B WAN ESP ingress and B decrypted SA counters rise. B LAN pcap sees no TCP SYN `10.10.20.15→10.30.40.25:443`.

**Additional evidence:** B firewall drop log matches inner source `10.10.20.15`, destination `10.30.40.25:443` with “source zone not permitted”, or B's route lookup to the server enters another VRF.

**Inference:** The tunnel data path delivered packets to gateway B; **post-decrypt firewall/route/VRF** is suspect, not Internet ESP loss. If counters are aggregate only, obtain per-flow evidence before asserting.

**Next steps:** Read-only ACL policy ID, per-VRF route/FIB, host/backend firewalls, and pre/post-security-hook inner captures. Never add allow-all or change source identity.

## 42. Scenario H — Outbound via VPN, Return via Private Link Hits Stateful Drop

**Symptom:** A already failed over routes to VPN, while B still prefers the private link for `10.10.20.0/24`. Server B receives SYN and sends SYN-ACK; client A never gets it.

**Evidence:**

```text
A inner pre-encrypt: SYN A→B
B post-decrypt: SYN A→B
B backend: SYN received, SYN-ACK transmitted
B private WAN egress: SYN-ACK toward 10.10.20.15
A VPN decrypt: no SYN-ACK
A private path ingress: stateful firewall drops reply as no matching state
```

**Inference:** Return **path asymmetry + stateful filtering** broke the handshake, not a non-listening server. Asymmetry is only a fault when state/policy/routing cannot handle it; some asymmetric routing architectures are valid.

**Next steps:** Bidirectional FIBs, NAT/conntrack ownership, BGP convergence/timers on B, firewall session logs, and packet arrivals. Aligning symmetric routes per design requires change approval and rollback.

## 43. Scenario I — Public Peer IP Changes After ISP Failover, Stale NAT-T State

**Symptom:** Private circuit drops, VPN A shifts to Internet ISP2; NAT public IP on A changes `192.0.2.1`→`192.0.2.77`. Gateway A retains old IKE SA briefly; UDP/4500 NAT-T data leaves, yet peer B accepts only the prior endpoint tuple or sends replies to the old IP.

**Evidence:** Post-NAT WAN A shows the new public source/port; WAN B sees IKE/ESP from the new address, yet SA/peer state/logs mismatch mapping; return UDP/4500 targets the pre-failover public IP.

**Inference:** Fault likely lies in **peer address/ID acceptance, NAT mapping mobility/state, and return routing**, not the HTTP backend. IKEv2 mobility/MOBIKE depends on implementation/config and is not enabled by default across all site-to-site gateways.

**Next steps:** Observe actual post-NAT public IP, peer config, NAT-T keepalives, SA endpoints/IDs and logs, and two-sided WAN captures. Only the owner modifies peer addresses/mobility policy or initiates controlled rekey; never clear live SAs to “update”.

## 44. Scenario J — Health Probe in Wrong VRF Triggers False Failover Behavior

**Symptom:** SD-WAN SLA dashboard says “VPN backup healthy”; private path degraded yet primary never left the FIB. Health probes run from the management VRF using the gateway source IP, while app traffic from `apps-vrf` uses different ACLs/routes.

**Evidence:** Probe from management VRF has low RTT; app `route get` picks private CE, TCP SYN leaves gateway private egress yet B never sees it. BFD/SLA path ID belongs solely to management probes, not the app route.

**Inference:** **Probe health does not represent the application path.** Trackers may use the wrong source/interface, threshold, or policy match; the VPN is not necessarily broken even though apps fail.

**Next steps:** Inspect probe target/source/DSCP/VRF/protocol, thresholds, per-app-source FIB, SD-WAN path-selection logs, and provider events. Never lower thresholds or pin all apps to backup before defining failover policies and SLAs.

## 45. Scenario K — BGP Established, Prefix Filtered at One Site

**Symptom:** Gateway A has BGP neighbor B `Established` over the backup tunnel, yet receives only some remote prefixes. `10.30.0.0/16` exists while newly added `10.31.5.0/24` is missing. App to the new subnet cannot route; old subnet works.

**Evidence:** A's received/accepted route table lacks `10.31.5.0/24` or B's advertised-routes are filtered by prefix-list/route-map while B's local FIB holds the subnet. SA selectors may already cover both ranges.

**Inference:** **BGP route distribution/policy** is strongly suspected, not necessarily missing CHILD SAs. A BGP TCP session does not mean every prefix passes.

**Next steps:** Inspect inbound/outbound prefix advertisements/filters, route limits, VRF/AFI, next-hop reachability, and B's return advertisements. Never advertise `0.0.0.0/0` or accept-all BGP to patch a missing subnet.

## 46. Scenario L — Overly Fast Failback Causes Repeated Connection Resets

**Symptom:** Provider private link flaps: BFD drops for a few seconds then recovers, SD-WAN flips private→IPsec→private repeatedly; users report gRPC stream resets while new small GETs occasionally succeed.

**Evidence:** Route-change logs at 09:03:10, 09:03:19, 09:03:27; HA firewall conntrack updates/old sessions drop on each flip; jitter/loss on the private link exceeds thresholds right after recovery. No long-term IKE auth failures seen.

**Inference:** Suspect **route flapping/hold-down/preemption/session continuity** driven by health feedback, not an IPsec rekey fault. This does not mean the private circuit needs no repair; provider degradation may be the initial trigger.

**Next steps:** Route/BFD/SLA time series, app old/new TCP tuples, gateway state sync, provider error counters, and owner failback policy. Do not raise timers by guesswork: overly long timers prolong real outages when primary genuinely dies.

## 47. Scenario M — Large HTTP Body Stalls on Backup IPsec Due to PMTU

**Symptom:** Small HTTPS GETs succeed on both private and VPN, yet large file downloads over backup VPN stall. TCP handshake and TLS ClientHello/ServerHello succeed; client A capture shows TCP retransmissions on large data. Server B shows data transmitted; ICMPv6 PTB or IPv4 Fragmentation Needed is blocked on return.

**Inference:** **PMTU black hole from tunnel encapsulation/ICMP filtering** matches size/scope better than total peer route loss. Still, backend queues/traffic shaping can look similar; check packet sizes/ICMP/MTU and app logs.

**Next steps:** Effective route MTU, tunnel overhead, TCP SYN MSS, DF flag/IPv6 PTB, size-correlated packet loss, and ICMP policy. Never reduce whole-host MTU or clamp MSS arbitrarily without owner/rollback.

## 48. Scenario N — Split DNS Sends Traffic Directly Out Internet

**Symptom:** Pre-failover, `orders.corp.example` resolved to `10.30.40.25` via private circuit. Post-failover, another resolver returned `203.0.113.25` (public WAF). IPsec SA, BGP, and private routes are all healthy, yet HTTPS clients get 403 from the public WAF.

**Inference:** **Requests actually hit a different destination IP**, bypassing the backup tunnel assumed to carry them. HTTP 403 comes from public WAF/app policy, not a VPN failure.

**Next steps:** DNS answers per client/resolver/time, actual app peer IP, search domain/TTL/cache/proxy, FIB to public IP, and WAF logs/request IDs. Never force routes to private IPs via production DNS overrides without verifying certificates/SNI and dependencies.

## 49. Scenario O — Post-HA-Failover ESP Counters Mistaken for Packet Loss

**Symptom:** Before failover on active gateway A1, `encrypted_pkts=2,000,000`; after failover on A2 (newly active), `encrypted_pkts=4,000`. Report calculates “1,996,000 packets lost”, even while a test GET succeeds.

**Inference:** Comparing **counters across different HA members/counter epochs** is invalid. Despite identical public peer IP/VIP, A1 and A2 hold separate state/counters; SPIs may also rotate. Never compute loss from decreasing counters without proving same SA/member/epoch.

**Next steps:** Record active member, SA identity/SPI, failover/rekey time, per-member time series, decryption on B, and app flow outcomes. Clearing counters/restarting statistics is unnecessary and destroys forensic evidence.

## 50. Scenario P — TCP/TLS Over VPN Healthy, Yet HTTP 504 Comes from Backend

**Symptom:** Client A calling HTTPS on B during failover gets HTTP 504 after 8 seconds. Packet traces at A/B prove TCP SYN/SYN-ACK, TLS handshake, and HTTP request bytes reached reverse proxy B. Proxy logs for request ID `req-P77` show upstream DB/app timeout; app B's database query took 7.5 s, while IPsec decrypt counters and routes stayed stable.

**Inference:** The VPN path and transport **delivered the request to the gateway/app**; HTTP 504 cannot be blamed on the tunnel from the status code alone. Backend/app dependency bottleneck is the primary suspect; still verify whether internal network calls between app B ↔ DB failed, which is a **separate flow** with different source/dest/path.

**Next steps:** Backend request traces, DB metrics, proxy upstream attempts/timeouts, response origin, and packet/log correlation; never tune IPsec DPD/rekey timers to fix HTTP application timeouts.

### 50.1. Summary of 16 Cases by Boundary

| Case | Primary suspect boundary | Decisive evidence |
| --- | --- | --- |
| A | Provider private forwarding | A private egress has SYN, B ingress does not; route stays private |
| B | FIB static route beats backup BGP | BGP RIB vs. actual source FIB |
| C | New subnet outside traffic selector | TSi/TSr, zero matching encrypt despite route |
| D | VTI route exists, SA fails to encrypt | Interface vs. matching SA counters/marks |
| E | A WAN has ESP, B WAN does not | Two-ended outer capture, ISP/NAT ACL |
| F | IKE OK, raw ESP blocked | UDP/500 works, protocol 50 blocked |
| G | B decrypts OK, backend sees nothing | B inner route/firewall drop |
| H | Asymmetric return, stateful drop | B private SYN-ACK vs. A VPN, conntrack |
| I | ISP failover shifts NAT peer endpoint | UDP/4500 public tuple/SA endpoint mismatch |
| J | SLA probe in wrong VRF | Probe source/path vs. app FIB |
| K | BGP prefix filter | Received/advertised prefixes, route-map |
| L | Fast failback/flapping | BFD/SLA/FIB timeline + old TCP resets |
| M | PMTU black hole over IPsec | Large data retransmissions + PTB/MTU |
| N | Split DNS shifts target to public WAF | Actual resolved peer/route/request ID |
| O | HA counter epoch changed | Gateway member/SPI identity |
| P | App/gateway 504 despite clean transport | Backend trace/DB timeout/HTTP provenance |

## 51. Synthesis Lab: Isolating Failover from Private WAN to Internet IPsec

### 51.1. Lab Conditions and Permissions

In an **authorized lab**, you have:

- **Site A:** client `10.10.20.15`, gateway A, primary private WAN, and backup VPN tunnel `vti0` via ISP.
- **Site B:** server `10.30.40.25:443` with read-only endpoint `GET /api/health`, gateway B receiving private or IPsec.
- IPsec peer public endpoints `192.0.2.1↔198.51.100.2`.
- Monitoring covers BGP routes/FIB, IKE/CHILD SA metadata, encrypt/decrypt counters, firewall drop logs, and client/proxy request IDs.
- You are allowed only to **read** routes/SAs/logs and send **one** approved GET in the current state. **Never intentionally sever a private circuit to induce failover** unless the instructor/owner provided an isolated lab and explicit authorization.

**Objective:** answer whether routing switched to backup, whether the SA handles the exact source subnet, where packets go and return, and if the app fails, what the narrowest suspect boundary is.

### 51.2. Step 1 — Document Test Scope

```text
RUN_ID=HYBRID-VPN-001
Time zone=UTC; source/time window fixed
Source IP=10.10.20.15, source VRF=apps-vrf
Destination=10.30.40.25:443/TCP
Name=orders.corp.example (record resolved IP)
Expected current path=private unless down, backup=IPsec VTI
IKE peers=192.0.2.1 and 198.51.100.2
Allowed probe=one GET /api/health, connect 3s / total 12s
Not permitted: route change, tunnel restart, SA/CT flush
Capture scope=two sites, header only if approved, ≤15s/60 packets
```

Values are templates; **never run directly on live production**. With multiple tenant VRFs, confirm app source/ingress interface; `ip route get` on a host may not capture full PBR for forwarded flows.

### 51.3. Step 2 — Snapshot Config and State

```bash
# In Linux lab gateway A if authorized:
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
ip -br link
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.30.40.25 from 10.10.20.15
ip -4 route get 198.51.100.2

# If strongSwan is used, read SA summary only:
swanctl --list-sas

# If FRR is used, read route/BGP only:
vtysh -c 'show bgp summary'
vtysh -c 'show ip route 10.30.40.25'
```

Run equivalents on gateway B/cloud VPN; record hostname/active HA member, SA identity, SPI/lifetimes, inner protected subnets, and return FIB. **Never** put raw `ip xfrm state`/full configs with secret material into tickets.

### 51.4. Step 3 — Snapshot Counters Before the Probe

| Source | Before field | What to lock down |
| --- | --- | --- |
| A private WAN | tx/rx, errors/discards | Interface and counter epoch |
| A VPN SA | outbound SPI, encrypted packets | Same SA identity before/after |
| A WAN | ESP/UDP 4500, drops | Exact ISP interface/NAT tuple |
| B WAN | received ESP/UDP 4500 | Exact active gateway B |
| B VPN SA | inbound SPI, decrypted packets/errors | Same peer/SA/window |
| B LAN | interface packets/ACL counters | Exact inner source/dest |
| App client/server | request ID, TCP state, status | Avoid mixing background flows |

If lacking permission to read a layer, record `NOT_AVAILABLE`; never infer 0.

### 51.5. Step 4 — Execute One Probe with Clear App Outcome

```bash
# Run on authorized client at confirmed time and DNS scope.
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://orders.corp.example/api/health'
```

Record exit code, stderr, and request ID if returned by the app. With proxy env vars, the tool may traverse an HTTP proxy instead of VPN; record the actual peer/route. **Never** disable certificate validation to turn a TLS failure into “network good”.

### 51.6. Step 5 — Hypothetical Timeline Dataset

```text
09:02:55Z  A FIB to 10.30.40.25: private-ce
09:02:55Z  B FIB to 10.10.20.15: private-ce
09:03:09Z  Private provider reports loss beyond CE
09:03:12Z  A link monitor fails; route changes to vti0
09:03:13Z  A IKE SA established, CHILD SA selectors valid
09:03:14Z  Client new SYN 10.10.20.15:51422→10.30.40.25:443
09:03:14Z  A inner capture: SYN
09:03:14Z  A encrypted packets +1 and UDP4500 WAN egress seen
09:03:15Z  B WAN UDP4500 ingress, decrypt success, B LAN sees SYN
09:03:15Z  B backend sees SYN, emits SYN-ACK
09:03:15Z  B FIB to 10.10.20.15 still private-ce
09:03:15Z  B private WAN egress sees SYN-ACK
09:03:15Z  A VPN return sees no SYN-ACK
09:03:17Z  Client TCP SYN retransmission, no TCP connect
09:03:35Z  B route convergence selects vti0 to 10.10.20.0/24
09:03:37Z  New SYN/SYN-ACK completes; HTTPS GET returns 200
```

This is an **exercise dataset**, not a live network. Multi-site timestamps are assumed synced enough for analysis; in production, record NTP/clock offsets or correlate via 5-tuple/sequence.

### 51.7. Dataset Questions and Answers

**Question 1. Did A encrypt the request?** Evidence indicates A encrypted a new packet for that exact flow at 09:03:14, given the concurrent inner SYN, outbound encrypted +1, and WAN UDP/4500. Confirm the counter wasn't background traffic; in this hypothetical dataset trace mapping suffices.

**Question 2. Did B receive and decrypt it?** Yes: B WAN UDP/4500, B decrypt success, and B LAN inner SYN. So do not prioritize “ISP dropped all ESP”.

**Question 3. Is server B listening on the TCP port?** Yes: backend received SYN and emitted SYN-ACK. Yet TLS/HTTP success wasn't proven on the failing attempt because the client never finished the handshake.

**Question 4. Where did packets stop?** Reply SYN-ACK exited B over **private WAN** while A was using VPN; if private stateful policies/routes fail, that is the suspect boundary. No need to alter proposals or DNS before clarifying return routing.

**Question 5. To what extent is root cause confirmed?** Data proves **asymmetric routing during the convergence window** likely contributed to the timeout. To confirm exact firewall/underlay drops, collect A private ingress, stateful drop logs, or provider evidence. Never label “BGP convergence is the sole root cause” while A's private segment remains unexamined.

**Question 6. What verification follows an approved change?** A fresh run with A+B routes/FIBs stable, same client source/port/Host, confirming SYN and SYN-ACK on the right IPsec path, TLS/HTTP outcome, old/new connection behavior, and rollback; confirm security policies remain intact.

### 51.8. Variant 2 — Bidirectional Routing Right, Yet SA Fails to Decrypt

```text
A private→VPN route move: done
A inner SYN observed, encrypted packets rise
A WAN UDP4500 observed; B WAN UDP4500 observed
B inbound SA decrypted packets unchanged
B logs ESP replay/ICV errors around matching SPI
Backend B sees no SYN
```

**Solution:** Prioritize **B-side IPsec acceptance/decrypt/replay/auth/state** over backend TCP. Still check SA SPI/rekey epoch: B may be tracking a different SA, and WAN UDP/4500 may be IKE/keepalives/background; raise confidence only when logs/replays/SPIs match the measured packets. **Never flush SAs** to test, as it destroys investigative evidence.

### 51.9. Variant 3 — Tunnel Healthy, DNS Picks Public Internet

```text
Old resolver answer: orders.corp.example → 10.30.40.25
New resolver answer: orders.corp.example → 203.0.113.25
curl peer: 203.0.113.25, http=403
A FIB for 203.0.113.25: default ISP direct
IPsec SA and private route for 10.30.40.25: healthy
```

**Solution:** The investigated failure is a **DNS/traffic path shift** or public WAF/auth policy, with no evidence VPN caused HTTP 403. Keep the hostname intact, inspect split DNS, actual peer, app/WAF logs, and trusted proxies; never force NAT or subnet routes by guesswork.

### 51.10. Step 6 — Before/After Comparison Table After Approved Change

| Criterion | Run before fix | Run after fix | Comparison condition |
| --- | --- | --- | --- |
| A selected path | VPN | VPN | Same source VRF, dest IP |
| B return path | Private | VPN | Exact prefix/source |
| A encrypt | Yes | Yes | Same peer, valid SA epoch |
| B decrypt | Yes | Yes | Same direction, no errors |
| Server SYN-ACK | Private egress | VPN encrypt egress | Two-way packet capture |
| Client TCP connect | Timeout | Established | New flow and timing |
| TLS/HTTP | Not started | GET 200 | Same endpoint, valid cert |
| Security policy | Unchanged | Unchanged except approved change | No unintended allow-all |

Numbers/columns are illustrative. One passing request post-fix does not prove all subnets/ports are healthy; additional runs may be required across services with regression/security owners.

## 52. Exercises with Answers

### Exercise 1 — What Can You Conclude from “VPN UP”?

Both IKE SA and CHILD SA are established, yet HTTPS times out. **Answer:** only that control/data security associations exist; check routes/selectors, encrypt/decrypt counters, firewalls, return path, and TCP/TLS/HTTP. Never call the tunnel healthy end-to-end.

### Exercise 2 — Private Interface Carrier UP, Yet Backend Unreachable

**Answer:** Carrier status does not reflect full provider transport. Check CE–PE/BGP/BFD, A private egress vs. B ingress, provider VRF/MPLS/attachment routes, and FIB; never shut down the interface by guesswork.

### Exercise 3 — IKE UDP/500 Passes, ESP Does Not

**Answer:** IKE succeeding does not prove ESP data is permitted. Determine whether NAT-T is active; check raw ESP protocol 50 or UDP/4500 path, bidirectional ACLs, and SA counters.

### Exercise 4 — Which Port Does NAT-T Use?

**Answer:** ESP may be wrapped in **UDP/4500** under NAT-T, and IKE can use UDP 500/4500. Raw ESP is IP protocol 50, not TCP port 50; never lump all UDP/4500 into one HTTP flow.

### Exercise 5 — CHILD SA Exists, Yet Flow Does Not Match

**Answer:** Inspect TSi/TSr, source subnet/port/protocol/inner NAT order, and routing/PBR; the CHILD SA may serve a different subnet.

### Exercise 6 — New Source Subnet Skips Tunnel, Old Subnet Works

**Answer:** Suspect traffic selectors/SPD, source firewall matches, route advertisements/VRF for the new subnet. Compare A/B selectors/return prefixes; never open `0.0.0.0/0` as a quick patch.

### Exercise 7 — Private Subnet Route Uses VPN, Peer Public IP Route Also Uses VPN

**Answer:** Risk of a recursive/underlay routing blackhole. Peer public IP normally must route via WAN/ISP per design, while private traffic uses VTI; check FIB/PBR/VRF.

### Exercise 8 — Backup BGP Established, Yet Packets Still Enter Private CE

**Answer:** BGP RIB does not equal kernel FIB. Preferred static routes, route tracking, policy tables, or administrative distance may still favor the private link.

### Exercise 9 — Prefix Advertised, Missing from A's Route Table

**Answer:** Inspect inbound/outbound prefix-lists/route-maps/communities, AFI/VRF, next-hop resolution, and best-path/FIB install; BGP neighbor Established is insufficient.

### Exercise 10 — Static Route Does Not Withdraw While Carrier Stays UP

**Answer:** Track objects may monitor only the local interface, not end-to-end provider forwarding. Check probe/BFD/SLA scope and route tracking; never edit metrics blindly.

### Exercise 11 — Does BFD Down Prove the App Subnet Is Broken?

**Answer:** Not necessarily; BFD checks bidirectional forwarding to the BFD peer over the configured path, not app prefixes/ports. It could also be a false flap from control-plane scheduling/drops/rate limits.

### Exercise 12 — IKE `AUTHENTICATION_FAILED`

**Answer:** Points to peer ID, certificate/PSK/trust/clock, insufficient to claim IP/route faults. Never share PSKs/private keys; inspect control-plane logs on both peers.

### Exercise 13 — IKE `TS_UNACCEPTABLE`

**Answer:** Points to mismatched traffic selectors/IPsec policy/inner CIDRs; read local/remote TSi/TSr, NAT, and source subnets. Never drop selector validation across all subnets.

### Exercise 14 — A Encrypt Counter +500, B Decrypt +490

**Answer:** Cannot yet conclude 10 packets dropped due to aggregate/background traffic, clock alignment, SA epoch/SPI, and replay/ICV/drop semantics. Require exact SA/flow/window and two-ended packet evidence.

### Exercise 15 — A Encrypt Counter Decreased After Test

**Answer:** Likely rekey/HA member switch/counter reset — **delta invalid** when counter epochs differ. Record the new SPI/member/timestamp and re-measure.

### Exercise 16 — B Decrypts Packets, Yet Server Sees No SYN

**Answer:** Prioritize B post-decrypt firewalls/VRF/routing/backend LAN/host ACLs. Obtain B decrypt → B LAN → server ingress captures rather than blaming the ISP once inner packets arrived at B.

### Exercise 17 — Backend Gets SYN, A Misses SYN-ACK

**Answer:** Check whether backend emitted SYN-ACK, B return FIB/SA, B private vs. VPN egress, A decrypt/NAT/conntrack, and firewalls. Do not claim the server isn't listening once SYN-ACK was sent.

### Exercise 18 — A→B via VPN, B→A via Private

**Answer:** Asymmetry can cause stateful drops if policy/state lacks support. Do not treat asymmetry as automatically broken; confirm reply arrival and firewall session semantics.

### Exercise 19 — Existing TCP Fails After Route Flip, New TCP Works

**Answer:** Suspect NAT/conntrack/5-tuple/session continuity/old path state; inspect per-flow TCP SEQ/ACK and translated source rather than calling the whole tunnel broken.

### Exercise 20 — New Connections Fail, Old Streams Keep Working

**Answer:** Policy/state for new SYNs, NAT port/selectors, or routes to new peers may differ while existing TCP reuses established state. Check the new-flow path and per-flow ACLs instead of extrapolating from old streams.

### Exercise 21 — After ISP Failover, VPN Peer Public IP Changes

**Answer:** Inspect NAT-T tuples, IKE peer identity/address acceptance, NAT state, return public IP, MOBIKE/version support, and SA rekey logs. Never force-clear SAs.

### Exercise 22 — Management-VRF BFD/Health Probe Good, App VRF Fails

**Answer:** Probe does not represent app source/routing. Check policy routes/VRFs, actual probe source/dest/protocol, SLA thresholds, and per-app data paths.

### Exercise 23 — Private/VPN Routes Share Prefix with Different Preferences

**Answer:** Read actual FIB route selection, static/BGP distances, PBR/ECMP, and track states. Do not guess which route is active from config lines alone.

### Exercise 24 — During Failback, Site A and B Switch at Different Times

**Answer:** Can create asymmetric returns and break sessions. Use route-event timelines on both sites, security state, hold-down/preemption policy, and packet evidence.

### Exercise 25 — `ping` 0% Loss Yet HTTPS 504

**Answer:** ICMP differs in source/port/size/route and 504 can originate at a proxy/backend; inspect TCP/TLS/HTTP request IDs, SYN/ACK, source routes/ACLs, and backend traces.

### Exercise 26 — Small GET OK, Large Download Stalls Over Backup VPN

**Answer:** Suspect PMTU/MSS/ICMP black hole due to ESP/NAT-T overhead; check packet sizes/DF/ICMPv6 PTB/TCP retransmits and tunnel MTU. Never set MSS blindly.

### Exercise 27 — IPv4 Route OK, IPv6 Fails

**Answer:** Check IPv6 routes/VRFs, ND, firewalls, selector/SA support, AAAA records, and ICMPv6 PMTUD; never assume IPv4 NAT-T rules suffice for IPv6.

### Exercise 28 — Post-Failover DNS Returns Public IP Instead of Private

**Answer:** Traffic may take **direct Internet/WAF** instead of site-to-site. Record actual peer/resolver/route and app/WAF status; do not tune IPsec when flows never touch the tunnel.

### Exercise 29 — `curl http_code=000`

**Answer:** No HTTP response status received — could be DNS/connect/TLS/timeout; check exit code/stderr/timings. Never report HTTP 500.

### Exercise 30 — TLS Cert Mismatch While SYN/ACK Succeeds

**Answer:** TCP path completed to the peer; prioritize cert/SNI/trust/hostname/clock/proxy instead of blaming VPN packet loss.

### Exercise 31 — HTTP 403 After DNS Switched to Public WAF

**Answer:** WAF/authz routes can return 403; check request ID, actual peer, and response origin. 403 does not prove the site-to-site tunnel is broken.

### Exercise 32 — HTTP 504 from B Reverse Proxy

**Answer:** Backend app/DB timeouts or route/proxy retries can cause 504, not automatically VPN loss. Use proxy upstream logs, app traces, TCP transport evidence, and request IDs.

### Exercise 33 — Cloud VPN Console “Available”, App Subnet Fails

**Answer:** Overall status does not prove per-subnet route table association/propagation/ACLs/return. Inspect cloud attachments, effective routes, tunnel counters, and vNIC/server logs by timestamp.

### Exercise 34 — Low Conntrack Count at End of Test

**Answer:** Count is a gauge; table exhaustion may have peaked mid-test. Inspect time series/`insert_failed`/drop events for the exact node/epoch; never flush conntrack.

### Exercise 35 — WAN Pcap Shows UDP/4500, B Sees No Inner SYN

**Answer:** UDP/4500 may be IKE/keepalives/ESP for other flows; inspect SPI/SA counters/decrypt and inner captures, capture drops/filters/time, rather than immediately assuming a B decrypt bug.

### Exercise 36 — Packet Pcap Reports `dropped by kernel` = 200

**Answer:** Usually packet loss **in the capture path/kernel socket buffer**, not automatically WAN loss. Narrow filters/snaplen, check collector CPU, and cross-check app sequences/two-end captures.

### Exercise 37 — Does Gateway `rx_dropped=0` Prove Zero Packet Loss?

**Answer:** No, only a metric at that interface/epoch; packets can drop upstream, on SA replay/ICV, firewalls, CPU queues, or backends. Check multiple boundaries.

### Exercise 38 — BGP Route Withdrawn, App Does Not Fail Over

**Answer:** Static/PBR/VRF/SD-WAN policies may still prefer the private link; inspect exact source/dest FIB and route tracking. BGP withdrawal is only one layer.

### Exercise 39 — Failures Appear Only After Returning to Private Link

**Answer:** Prioritize failback/preemption/hold-down, BGP route flaps, existing sessions still using VPN, and B's return route; build a timeline instead of checking IKE logs alone.

### Exercise 40 — After Route Change, One GET Returns 200: Whole Site Fixed?

**Answer:** Not yet. Verify right private/backup paths, source subnets, return routes, IP families, old/new TCP, large payloads/MTU, policy isolation, error rates/tail latency, and rollback. One HTTP 200 does not certify the entire hybrid network.

## 53. Frequently Asked Questions When Troubleshooting VPN and Hybrid Networks

### 53.1. Why Does Tunnel Report UP While Site B Is Unreachable?

Because IKE/CHILD SA status does not validate all routes, traffic selectors, firewalls, NAT, and return paths. In particular, an **aggregate SA** can carry background traffic while an app subnet is unprotected or B's route to source A is wrong. Pick exact 5-tuples and verify encrypt/decrypt directions and FIBs at both sites.

### 53.2. Does Private Circuit UP Rule Out Carrier Faults?

No. Interface carrier reflects only the local port/next hop per implementation. Provider MPLS VRFs, PE routes, cloud attachments, cross-connects, or underlay forwarding can fail inside while Ethernet stays UP. Obtain provider evidence and two-ended packets/routes.

### 53.3. BGP Is Established — Why Doesn't Backup Work?

A BGP session does not guarantee all prefixes are advertised/received/accepted/installed into the FIB. Static routes/tracking, VRF/PBR, next-hop recursion, or policies can keep data flows on the private link. Check actual route lookups for the app source, not just neighbor summaries.

### 53.4. Why Does DPD Miss Short Outages?

DPD/liveness depends on timers, peer CPU, and control-plane reachability. Links can drop data for several seconds before an IKE SA is declared dead; conversely, DPD can time out when control traffic is rate-limited. Never rely solely on DPD for app SLA health.

### 53.5. What Should You Do When Peer A Encrypts Yet B Decrypt Does Not Rise?

Verify SPI/SA epoch/counter identity and **outer packets on WAN at both ends**. If B WAN sees no ESP/NAT-T, suspect ISP/ACL/peer routing; if B WAN sees it yet decrypt doesn't rise, suspect SA SPI/replay/ICV/policy (after excluding IKE/background/other SAs). Never clear SAs right away to test.

### 53.6. Does NAT-T Automatically Fix All NAT and Asymmetric Routing?

No. NAT-T transports ESP across NAT by negotiation, yet does not fix inner source subnet NAT, firewall policies, reverse paths, peer identities, MTU, routing loops, or IKE SA liveness. CGNAT/ISP NAT mapping timeouts can also disrupt peers.

### 53.7. Can You Sniff HTTP Paths Over WAN ESP?

Not from encrypted ESP packets without lawful decryption mechanisms and permissions. WAN captures mostly reveal peer IPs, UDP 500/4500/ESP, and observable timing/sizes/SPIs; **inner TCP/TLS/HTTP** requires pre/post-xfrm captures at both ends plus app/proxy logs. Even inner HTTPS captures hide HTTP paths/statuses while TLS stays encrypted.

### 53.8. Does One Failing `ping -M do` Prove an MTU Black Hole?

No. ICMP may be blocked or rate-limited; `-s` specifies ICMP payload rather than total MTU, and routes/protocols differ from the app. Combine TCP MSS/segment sizes, DF/ICMP Fragmentation Needed, IPv6 PTB, small vs. large traffic, tunnel overhead, and server logs.

### 53.9. Can We Shift All Traffic to Backup to “Isolate the Fault”?

That is a **production change** risking ISP/crypto gateway overload, changed source IPs/NAT/firewall trust, and dropped sessions. Never do it without owner approval, traffic budget, health checks, security review, rollback, and on-call monitoring. Read-only diagnosis suffices to produce a narrow change proposal.

### 53.10. Do Failover and Failback Need the Same Timers?

There is no universal timer rule. Architectures use detection/hold-down/preemption to balance convergence against flapping; appropriate values depend on SLA, link loss patterns, BFD, BGP, and session continuity. Collect time series before proposing changes rather than tuning “faster” to a fixed number.

### 53.11. Should We Log the Full XFRM/PSK Table to Debug Auth?

No. Some SA dumps expose cryptographic key material, peer identities, or tenant CIDRs. Collect only **redacted** IKE negotiation errors, SA SPIs, selected proposals, selectors, lifetimes, and counters from safe tools/owners; never put PSKs, secrets, or private keys into tickets.

### 53.12. Why Does `conntrack` Show No Session Even Though the App Sent Requests?

The flow may never have reached the gateway, state may live in ASICs/another namespace/backend, packets may have dropped pre-CT, a proxy may have terminated it, or the tool lacked permissions/view of the right table. **No entry** does not prove no packets existed; check sources/captures/hooks, driver offloads, and CLI exit codes.

### 53.13. On Managed Cloud VPN Without `tcpdump` Access at the Gateway, What Do We Do?

Use cloud VPN tunnel metrics/logs, route tables/attachments/propagations, VPC/VNet flow logs, and captures from authorized workloads/vNICs/edges; request unobserved telemetry from the provider/owner. **Never fabricate** decrypt/ESP states just from seeing Cloud tunnel “Available”.

### 53.14. If Requests to Domain Names Fail While Private IPs Work?

Prioritize split-horizon DNS, search domains, A/AAAA responses, proxy variables, TLS SNI/hostname, and DNS cache. Direct IP tests for TLS change hostname validation; preserve SNI via suitable lab tests without disabling cert verification.

### 53.15. Does High Tunnel Latency Mean the Private Route Is Wrong?

Not necessarily. Latency can stem from ISP RTT, encryption CPU, queues, retransmissions, app backends, or longer physical paths. Inspect actual BGP/FIB paths, per-link RTT/loss/queue metrics, TCP connect vs. TLS vs. TTFB, and backend spans.

### 53.16. Does One HTTP 200 After a Change Certify the Fix?

No. Confirm **exact active path**, symmetric/asymmetric return policy, multiple source subnets, protocols/IP families, large bodies/MTU, established/new connections, TLS certs/security policies, and provider/backup behavior, plus error rates/tail latency across the change-plan window.

## 54. Incident Report Template and Proper Owner Handoff

Reports must let others reproduce the **exact flow, transport path, SA/route, and clock**:

```text
INCIDENT ID / UTC BEGIN-END / TIMEZONE:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Impact: affected sites/subnets/users/protocols/percent:
Source IP/subnet/VRF/zone, client hostname/node, test owner:
Destination DNS name, A/AAAA resolved peer, dest IP:port:
Expected primary private circuit and backup (VPN or direct Internet):
Site A/B gateway identities, HA active members, ISP/CE/PE interfaces:
Private circuit ID/provider state/underlay link counters:
VPN IKE peer public IP/port, version, IKE SA status/errors:
CHILD SA selector/source/dest, SPI in/out, epoch and counters:
DPD/rekey/NAT-T status, ESP/UDP4500 paths and peer translations:
Route control plane: BGP/BFD peers, received/advertised prefixes:
Route data plane: source FIB/PBR/VRF/table, chosen next-hop/path:
Return route at B for exact source IP/VRF, asymmetry assessment:
Firewall/NAT policy IDs, inner/outer translated tuples, CT state:
Time of route/SLA/BGP/SA transitions and clock offsets:
Snapshot BEFORE: selected interface/SA/firewall counters and epoch:
Snapshot AFTER: same sources; valid deltas or DELTA_INVALID:
Probe details: one approved request, timeout, exit code/stderr:
Client DNS/TCP/TLS/HTTP/gRPC timings and actual response status:
Captures: A inner/A WAN/B WAN/B inner/server + return interfaces:
Each capture interface/filter/snaplen/count/dropped by kernel:
Last-seen packet, next boundary absent and alternative paths:
Remote app/proxy logs, request/trace ID and backend status:
Packet loss/MTU/MSS/ICMP PTB/ESP errors if relevant:
Observed facts, supported hypotheses, untested alternatives:
Security/data minimization: no keys, redact IPs/tokens, retention:
Provider/cloud/network/security/app owner for next evidence:
Approved intervention/change ID, risk, rollback and post-change tests:
Confidence and limitations of conclusion:
```

### 54.1. Example of a Properly Scoped Conclusion

> “From 09:03:12 to 09:03:17 UTC, client `10.10.20.15` called `10.30.40.25:443`. Site A route lookup for the app source picked backup IPsec `vti0` after the private path degraded; matching CHILD SA outbound counter and WAN UDP/4500 rose as SYN left. Site B WAN received UDP/4500, decrypted, and delivered SYN to the server; the server emitted SYN-ACK. However, Site B's FIB simultaneously still pointed **private CE** for return prefix `10.10.20.0/24`, and SYN-ACK was seen exiting the private interface rather than B IPsec outbound. Client A retransmitted SYN and timed out. Data proves **asymmetric return paths during the convergence window**; network owners must verify A's private ingress/stateful firewall drops and coordinate bidirectional route failover under change control. No basis to edit IKE proposals or backend HTTP.”

This conclusion links **forward+return paths, timestamps, FIB, SA, pcaps, and app** rather than merely saying “VPN failed”. If WAN captures are missing, state lower confidence and collect missing segments.

### 54.2. Example of an Inadequate Conclusion

> “Tunnel UP yet HTTPS timed out, must be IPsec broken. Flush SA, disable firewall, and force routes to Internet.”

Wrong because tunnel status does not describe routes/selectors/return/TLS/HTTP, and proposed actions break security boundaries or disrupt many flows. Insufficient evidence to justify changes.

### 54.3. Boundary-Based Owner Handoff

| Isolated suspect point | Right owner | Evidence to send |
| --- | --- | --- |
| LAN source/VLAN/ARP/VRF | LAN/platform networking | Client route, gateway ingress, ARP/ND, ACL |
| CE–PE/private transport | ISP/provider/circuit owner | Circuit ID, UTC, A egress/B ingress, BGP/BFD |
| Public underlay/ESP block | ISP/firewall/cloud edge | Peer IP/ports, ESP/UDP 4500 packet times, ACL logs |
| IKE/CHILD SA negotiation | VPN/security platform | IKE events, selectors, SPIs, rekey timing, no keys |
| Route/BGP/SD-WAN failover | Hybrid network engineer | Both-site FIBs, prefixes, trackers, path transitions |
| NAT/conntrack/return ACL | Firewall/security owner | Inner/outer tuples, rule IDs, state/drop logs |
| PMTU/queue/loss | Network transport/host owner | Size-based traces, PTB, MSS, qdisc, tunnel path |
| DNS/name/IP family | DNS/platform team | Resolver, A/AAAA, actual peer, search/TTL |
| TCP/TLS/HTTP/gRPC backend | Application/edge owner | Trace/request ID, TCP/TLS events, upstream logs |

**Inability to observe** a hop due to RBAC/provider is no reason to infer “no fault there”; state exact commands/counters needed from the owner. “COMPLETED/WRITTEN” on a lesson document indicates only that the material was written and checked per workflow, **not** that production systems were fixed or published QA passed.

## 55. Completion Checklist and Core Message

An investigation of **site-to-site, private circuit, and backup Internet** meets quality standards when:

1. **Confirmed symptom and scope:** source/destination subnets, VRF, protocol, port, IP family, DNS name, and time window.
2. **Classified active vs. desired paths:** private circuit, VPN over Internet, or direct Internet; confirmed real FIB/PBR instead of just link/tunnel UP.
3. **Checked underlay to public VPN peer:** ISP routes, UDP 500/4500/ESP mode, NAT-T/peer IPs, and bidirectional firewalls.
4. **Separated IKE SA and CHILD SA:** identities/proposals, selectors, inbound/outbound SPIs, DPD/rekey, errors per direction.
5. **Measured flow encryption/decryption accurately:** same SA/member/SPI/epoch and time; never mapped aggregate counters arbitrarily to one GET.
6. **Verified routing control and data plane:** BGP/BFD/static/track, received/advertised prefixes, preferred FIB, VRF, PBR, and longest prefix.
7. **Verified Site B return path:** source subnet A route, asymmetric design, stateful ACL/conntrack/NAT compatibility.
8. **Distinguished provider circuit “UP” from real forwarding:** CE/PE, cloud attachment, BFD/SLA, and two-point captures.
9. **Measured from two ends:** A inner → A WAN → B WAN → B inner → backend plus return, noting capture drops/filters/clocks.
10. **Separated inside- vs. outside-tunnel NAT:** underlay NAT-T, inner overlapping subnet translation, and direct Internet SNAT.
11. **Checked MTU/PMTUD:** ESP overhead, TCP MSS, IPv4 Fragmentation Needed/IPv6 Packet Too Big, small-vs-large requests.
12. **Checked link quality:** interface errors/discards, TCP retransmits, RTT/jitter/loss, qdisc/crypto CPU/throughput with accurate scopes.
13. **Separated DNS/TCP/TLS/HTTP:** split DNS/AAAA, actual peer, SYN/SYN-ACK, certificates/SNI, app/gRPC status, and request IDs.
14. **Evaluated failover/failback timelines:** SLA/BFD, route withdrawals, rekeys, HA members, session age, route flapping/hold-downs.
15. **Measured before/after in a controlled manner:** same gateway/VRF/SA/counter epoch, valid deltas; never treated counter drops across rekeys/HA as loss.
16. **Preserved security and permissions:** never dumped XFRM secrets, PSKs/private keys, or full payloads; never flushed SAs/CT, disabled firewalls, or edited BGP routes arbitrarily.
17. **Formed verifiable conclusions:** last-seen boundary, competing hypotheses, missing evidence, owner, and change/rollback plan.
18. **Performed approved post-verification:** forward/return, private/backup paths, old/new sessions, multiple subnets/families, size-specific probes, app outcomes, and security regressions.

**Core takeaway:** **Private circuit UP does not prove end-to-end forwarding; IKE SA UP does not prove packets entered CHILD SA; BGP Established does not prove FIB picked backup; and HTTP 504 does not say the cause lies in the VPN.** Start from the **exact source→destination flow**, determine the **real path and return path**, correlate **FIB, selectors, SA encrypt/decrypt counters, two-site captures, and app logs on one timeline**, and isolate the narrowest boundary supported by evidence. That is **NETWORK_TROUBLESHOOTING**: observe first, falsify hypotheses, and edit configurations only with approval and a rollback plan.
