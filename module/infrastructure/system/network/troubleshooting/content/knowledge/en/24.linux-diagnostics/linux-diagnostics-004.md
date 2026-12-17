# Inspecting Neighbor Tables and Layer 2 Address Resolution Failures

A Linux server resolves DNS properly, has a default route, and its network interface reports **UP**, yet all TCP connections to external systems time out. Checking the neighbor table shows the gateway address in **FAILED** state. On another host, the gateway appears **STALE** even though applications still work fine. If an operator simply sees "not REACHABLE" and flushes the cache or restarts the network interface, they risk destroying evidence and disrupting healthy connections.

This lesson belongs to the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to identify the exact IP address Linux must resolve to a Layer 2 link address, read IPv4/IPv6 neighbor tables, inspect ARP or Neighbor Discovery (ND), and correlate routes, interfaces, VLANs, bridges, namespaces, packet captures, and logs to isolate the root cause. Layer 2 checks are part of a broader workflow spanning DNS, IP, routing, TCP, TLS, and HTTP; they **do not replace** evidence from those remaining layers.

The interface names **eth0**, **ens192**, **br0**, **vlan120**, MAC addresses, and IP addresses below are **illustrative**. The ranges **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **2001:db8::/32** are reserved for documentation. Only run measurements or packet captures on hosts, VLANs, and networks you are authorized to access. Configuration changes are kept strictly separate from the read-only observation workflow.

## 1. Learning Outcomes and Diagnostic Boundaries

After this lesson, you will be able to:

1. Distinguish an **on-link** destination address from an **off-link** destination and identify the next hop whose MAC the kernel must resolve.
2. Interpret IPv4 **ARP Request/Reply** and IPv6 **Neighbor Solicitation/Advertisement** from PCAPs.
3. Accurately read NUD states: **INCOMPLETE, REACHABLE, STALE, DELAY, PROBE, FAILED**, along with **PERMANENT** and **NOARP** in special cases.
4. Know when a missing neighbor entry is normal, when FAILED is significant, and when an incorrect MAC entry causes blackholing.
5. Use **ip route get**, **ip neigh**, **ip -s link**, **tcpdump**, **ip monitor**, **bridge**, and bounded probes.
6. Isolate faults caused by the gateway, VLAN/trunk, switch port, bridge, ARP/ND filtering, duplicate IPs, proxy ARP/NDP, namespaces, VPNs, or routing.
7. Separate successful Layer 2 resolution from successful Internet/TCP/TLS/HTTP access.
8. Write evidence-based findings rather than flushing caches en masse or editing routing tables by guesswork.

**Scope:** This lesson focuses on Linux Ethernet/VLAN/bridge setups and IPv6 ND on local links. Wi-Fi, bonding, EVPN/VXLAN, containers/CNIs, hypervisors, and specialized NICs can change the observation point; in those cases, verify the topology and measurement permissions first.

## 2. Why Knowing the IP Address Still Doesn't Send an Ethernet Frame

For IPv4/IPv6 over an Ethernet link, the kernel first consults the routing table to choose **an egress interface and next-hop IP**. To encapsulate the packet inside an Ethernet frame, the host needs **the MAC address of that next hop on the same link**.

~~~mermaid
flowchart TD
    A["Application sends to destination IP"] --> B["Kernel checks route / policy tables"]
    B --> C{"Is destination on-link?"}
    C -->|Yes| D["Neighbor target = Destination IP"]
    C -->|No| E["Neighbor target = Gateway IP"]
    D --> F["IPv4 ARP / IPv6 NS-NA"]
    E --> F
    F --> G{"Valid MAC address resolved?"}
    G -->|Yes| H["Build L2 frame and transmit on link"]
    G -->|Not yet| I["INCOMPLETE / probe / FAILED per state"]
    H --> J["Router or host receives packet, continues IP/TCP/TLS/HTTP"]
~~~

**Key rule:** For off-subnet destinations, the host **does not ARP for the Internet server's IP**. It ARPs for the **IPv4 gateway**, or uses ND to find the MAC of the **IPv6 next hop**, which often uses a link-local address **fe80::...**.

Example:

~~~text
Client:   192.0.2.10/24 dev eth0
Gateway:  192.0.2.1 dev eth0
Server:   203.0.113.80:443

Packet destination IP:    203.0.113.80
On-link ARP target:       192.0.2.1
Ethernet destination MAC: Gateway's MAC, not server's MAC
~~~

If the destination is **192.0.2.20/24** on the same link, the host can ARP directly for **192.0.2.20**. That is why **route lookup must precede checking the neighbor table**; inspecting the wrong target IP leads to false diagnoses.

## 3. IPv4 ARP: Asking Who Has the Next Hop's IP

IPv4 ARP maps an on-link IPv4 address to a MAC address. On Ethernet, an ARP Request is typically **broadcast to FF:FF:FF:FF:FF:FF** within the broadcast domain/VLAN; an ARP Reply is usually unicast back to the requester, though gratuitous ARP and other implementation behaviors also exist.

~~~mermaid
sequenceDiagram
    participant A as Linux A 192.0.2.10
    participant S as Switch/VLAN120
    participant R as Gateway R 192.0.2.1
    A->>S: ARP Request: Who has 192.0.2.1? Tell 192.0.2.10
    S->>R: Broadcast within corresponding VLAN
    R-->>A: ARP Reply: 192.0.2.1 is at 02:00:5e:00:53:01
    Note over A: Cache neighbor 192.0.2.1 → Gateway MAC
    A->>R: Ethernet frame with IP destination 203.0.113.80
~~~

Fields to record when analyzing ARP:

| ARP/Ethernet Field | Meaning | Pitfall |
| --- | --- | --- |
| Opcode 1 / 2 | Request / Reply | Not every ARP packet belongs to the investigated flow |
| Sender Protocol Address (SPA) | IPv4 claimed by the sender | A packet can carry spoofed info |
| Sender Hardware Address (SHA) | MAC claimed by the sender | Cross-check consistency with Ethernet source |
| Target Protocol Address (TPA) | IP being resolved | Must be the routed next-hop or on-link IP |
| Ethernet dst broadcast | Request sent to broadcast domain | Broadcasts do not cross normal L3 routers |
| VLAN tag / ingress port | Physical/logical link of the packet | Wrong trunk/native VLAN stops Request from reaching gateway |
| Gratuitous ARP | Unsolicited address announcement/check | Inspect for MAC changes/IP conflicts; do not assume spoofing |

**Receiving an ARP Reply does not prove Internet routing behind the gateway works.** A router can answer ARP cleanly yet lack a WAN route or have a firewall blocking TCP/443.

## 4. IPv6 Neighbor Discovery Replaces ARP

IPv6 does not use ARP. **Neighbor Discovery** uses ICMPv6:

| Message | ICMPv6 Type | Related Function |
| --- | ---: | --- |
| Router Solicitation (RS) | 133 | Host requests router to send RA |
| Router Advertisement (RA) | 134 | Prefix info, default router, link settings |
| Neighbor Solicitation (NS) | 135 | Link-layer address resolution, reachability probe, and DAD |
| Neighbor Advertisement (NA) | 136 | Reply/update neighbor info |
| Redirect | 137 | Router can point to a better next hop on the same link |

When a host needs the MAC of **fe80::1** on eth0, it typically sends an NS to the **solicited-node multicast** address derived from the target address. The neighbor replies with an NA containing the target link-layer address option.

~~~mermaid
sequenceDiagram
    participant A as Linux A 2001:db8:20:1::10
    participant S as Switch/VLAN120
    participant R as Router R fe80::1
    A->>S: NS: Who has fe80::1?
    S->>R: IPv6 solicited-node multicast on link
    R-->>A: NA: fe80::1 is at 02:00:5e:00:53:01
    Note over A: Neighbor entry fe80::1 → Router MAC on eth0
    A->>R: Frame toward 2001:db8:100::80 via router MAC
~~~

**IPv6 Hop Limit 255** is a critical validity check for on-link ND messages; ND packets arriving with an invalid Hop Limit can be discarded. A next hop like **fe80::1 dev eth0** is normal and must be paired with its **interface/zone**. Two different interfaces can both use `fe80::1` while referring to two completely different neighbors.

### DAD Is Not Next-Hop Resolution

**Duplicate Address Detection (DAD)** typically sends an NS from source **::** to check whether an address the host intends to use is already taken on the link. When DAD fails, the host's own address may be marked **dadfailed**. That is an issue with **the host's own address**, distinct from **NUD FAILED** on a gateway entry. Do not apply the same fix to both.

## 5. Linux Neighbor Table Covers Both IPv4 and IPv6

The **ip neigh** (or **ip neighbor**) command queries the kernel-managed neighbor table. It holds per-neighbor state for a specific **interface** and **network namespace**.

Example output:

~~~text
192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 REACHABLE
192.0.2.20 dev eth0 lladdr 02:00:5e:00:53:20 STALE
192.0.2.55 dev eth0 INCOMPLETE
192.0.2.56 dev eth0 FAILED
fe80::1 dev eth0 lladdr 02:00:5e:00:53:01 router REACHABLE
2001:db8:20:1::20 dev eth0 lladdr 02:00:5e:00:53:20 STALE
~~~

Lines are **illustrative**; exact ordering and fields can vary across versions. The **dev** field is as important as the IP: an entry on `eth0` does not represent the same IP on `vlan120` or in another namespace.

### Basic Read-Only Commands

~~~bash
date -Is
ip -br link
ip -br address
ip -4 route show
ip -6 route show
ip -4 neigh show
ip -6 neigh show
ip neigh show dev eth0
~~~

To inspect specific entries:

~~~bash
ip -4 neigh show to 192.0.2.1 dev eth0
ip -6 neigh show to fe80::1 dev eth0
ip neigh show nud failed
ip neigh show nud incomplete
~~~

A missing entry in the table **is not automatically an error**: the neighbor may not have been contacted yet, an old entry may have been garbage-collected, or the kernel hasn't needed to send packets there. Run a route lookup, trigger an **authorized** test probe, and observe how the entry and ARP/ND behave.

## 6. Neighbor Unreachability Detection (NUD) and States

| State | Approximate Description | Immediate Action Needed? |
| --- | --- | --- |
| **NONE** | No state/info established yet | Not automatically an error |
| **INCOMPLETE** | Actively attempting link-layer address resolution | Watch NS/ARP and timers |
| **REACHABLE** | Recent reachability confirmation per stack rules | Good for L2; does not verify upstream Internet |
| **STALE** | Cached MAC exists without recent confirmation | **Not an error**; usually still usable |
| **DELAY** | Stale entry reused; waiting before probing | Can be a normal transition |
| **PROBE** | Sending unicast probes to verify reachability | Wait for result; suspect fault if no response |
| **FAILED** | Kernel could not resolve/verify neighbor after retries | Worth investigating on that exact interface/flow |
| **NOARP** | Entry/device uses special handling without dynamic NUD | Do not apply standard Ethernet NUD assumptions |
| **PERMANENT** | Static entry exempt from dynamic NUD aging | Does not guarantee MAC is current or device is alive |

~~~mermaid
flowchart LR
    A["No entry"] --> B["INCOMPLETE"]
    B -->|"ARP Reply / NA received"| C["REACHABLE"]
    B -->|"Retries exhausted"| F["FAILED"]
    C -->|"Reachable timeout expires"| D["STALE"]
    D -->|"Entry reused"| E["DELAY"]
    E -->|"No confirmation yet"| P["PROBE"]
    P -->|"Valid confirmation received"| C
    P -->|"Probing fails"| F
    F -->|"New traffic triggers retry"| B
~~~

This is a simplified diagram of NUD mechanics; **IPv4 ARP and IPv6 ND differ in timers and confirmation details** depending on the Linux kernel/driver. A neighbor can also be confirmed via upper-layer progress hints per kernel policy, so transitions to `REACHABLE` do not always correspond 1:1 with a visible new NA/ARP Reply.

**STALE is not FAILED.** A `STALE` entry still holds a cached MAC and can transmit frames; if data/ACK confirmation arrives, the kernel can promote it back to `REACHABLE` without broadcasting immediately. `FAILED` proves the kernel failed to resolve or reach the neighbor in recent attempts, yet **does not reveal which switch or router caused it**.

## 7. Route First, Neighbor Second: Start from the Real Destination

Start with the **application's exact destination IP**, source, namespace, VRF, and policy. On the host:

~~~bash
ip -4 route get 203.0.113.80
ip -6 route get 2001:db8:100::80
~~~

Off-link IPv4 example:

~~~text
203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10
~~~

→ The neighbor to inspect is **192.0.2.1 dev eth0**.

On-link IPv4 example:

~~~text
192.0.2.20 dev eth0 src 192.0.2.10
~~~

→ The neighbor to inspect is **192.0.2.20 dev eth0**.

Off-link IPv6 example:

~~~text
2001:db8:100::80 via fe80::1 dev eth0 src 2001:db8:20:1::10
~~~

→ The neighbor to inspect is **fe80::1 dev eth0**, not `2001:db8:100::80`.

A route can be configured or policy-marked **onlink** even if the address falls outside the prefix implied by the netmask; that is why you use a **live route lookup** rather than guessing from netmasks. If the app binds a source address, uses fwmarks, VRFs, or another namespace, a default-context `route get` **may not reflect** the live flow.

## 8. Check Interface State Before Chasing ARP/ND

Common read-only commands:

~~~bash
ip -br link show
ip -d link show dev eth0
ip -s link show dev eth0
ip -4 addr show dev eth0
ip -6 addr show dev eth0
ip -4 route show dev eth0
ip -6 route show dev eth0
~~~

Distinctions:

- **UP** in flags indicates administrative enablement; **LOWER_UP** indicates carrier/lower layer readiness, without guaranteeing the switch VLAN is right.
- **NO-CARRIER** or RX/TX errors/drops can point to link, transceiver, duplex, or driver issues.
- A wrong IP/prefix length makes the kernel misclassify on-link vs. off-link, targeting the wrong ARP address.
- The actual interface may be **vlan120**, a bond, bridge, tap, veth, tunnel, or inside a namespace; capturing on `eth0` in the wrong place misses the flow.
- Interface counters are **aggregate**, and do not prove the exact incident packet dropped there.

Having RX bytes and link `UP` **does not rule out** broadcast ARP or solicited-node multicast being filtered at L2.

## 9. Observing Neighbor Transitions Over Time Without Flushing Cache

Between two short snapshots:

~~~bash
date -Is
ip -s neigh show dev eth0
ip neigh show nud failed
~~~

Watching neighbor events on Linux:

~~~bash
ip monitor neigh dev eth0
~~~

**ip monitor** is a continuous event stream; run it only during an authorized investigation window and press **Ctrl+C to stop**. On some iproute2 versions, filtering `monitor` by `dev` differs in syntax; if unsupported, run **ip monitor neigh** and filter the output manually by interface.

Record the timestamps when entries move from **INCOMPLETE → FAILED** or **STALE → DELAY → PROBE → REACHABLE/FAILED**. State transitions tell far more than a single healthy snapshot. Never run **ip neigh flush** just to watch entries reset: that erases evidence and triggers new ARP/NS bursts across active traffic.

## 10. Capturing ARP with tcpdump to See Questions and Answers

On the exact interface belonging to the VLAN/link, with authorization:

~~~bash
sudo tcpdump -i eth0 -e -nn -tttt -vv -c 60 'arp'
~~~

**-e** prints Ethernet headers, essential for checking source/destination MACs; **-nn** disables name resolution; **-tttt** prints human-readable date/time timestamps; **-c 60** caps packet count. Illustrative output:

~~~text
10:02:01 ARP, Request who-has 192.0.2.1 tell 192.0.2.10
10:02:01 ARP, Reply 192.0.2.1 is-at 02:00:5e:00:53:01
~~~

If a PCAP is needed for comparison:

~~~bash
sudo tcpdump -i eth0 -e -nn -s 128 -c 100 \
  -w /secure/incident/arp-client.pcap 'arp'
~~~

The path is illustrative; ensure an authorized directory exists beforehand. **-s 128** usually covers simple Ethernet ARP, though stacked VLAN tags or extra encapsulation might be truncated; document capture limits.

| Observation | Grounded Interpretation | Cannot Conclude Yet |
| --- | --- | --- |
| Host sends repeated ARP Requests | Kernel is seeking the target's MAC | Gateway definitely received the request |
| ARP Reply with expected IP/MAC reaches host | Neighbor resolution received a reply on-link | Internet behind gateway works |
| Zero ARP Requests in capture | Cache may already exist, wrong filter, or wrong interface | Kernel didn't want to send packets |
| Request seen at host, absent at gateway | Suspect link/L2 segment between points | Exact switch dropped it without more proof |
| Gateway sends Reply, host doesn't see it | Suspect return L2/filter/port-security | Gateway didn't send |
| Two different MACs reply for same IP | Possible duplicate IP, proxy ARP, or HA/gratuitous ARP | Definite attacker |

**Do not force ARP traffic to an off-link IP.** Pick the true next hop from route lookup. To observe during a test window, pair with an authorized app TCP connection or policy-compliant bounded ping; ARP packets may stay silent if a valid entry is already cached.

## 11. Bounded IPv4 Probing with arping

If an iputils-compatible **arping** is installed and the target is an IPv4 neighbor **directly on the same link**:

~~~bash
arping -I eth0 -c 3 192.0.2.1
~~~

Flags and syntax vary by `arping` implementation; check `--help` for the installed version. This probes at the link layer and does not replace a TCP connect test. Never run it against off-link Internet IPs or sweep ranges without authorization.

Cases:

- **ARP reply succeeds, IP ping fails:** ICMP Echo may be firewalled/rate-limited, upper-layer routing is wrong, or the gateway blocks ping; ARP still proves L2 response.
- **No ARP reply and `ip neigh` goes FAILED:** Inspect Requests/Replies on host, switch, and gateway alongside interface counters and VLANs.
- **ARP replies arrive from multiple MACs:** Check proxy ARP, VRRP/virtual IPs, HA, or IP conflicts; do not jump straight to spoofing.
- **arping succeeds, TCP/443 times out:** Isolate post-ARP layers: routing, NAT/firewalls, TCP listeners, TLS, or app.

**Pinging the IPv4 gateway is not an independent "ARP check":** ping also depends on ICMP policy and the host IP stack; keep each layer distinct when explaining results.

## 12. Capturing IPv6 NS/NA and Related RA Messages

For IPv6, capture ICMPv6 on the actual interface:

~~~bash
sudo tcpdump -i eth0 -e -nn -vv -s 0 -c 100 'icmp6'
~~~

Useful display filters in **Wireshark**:

~~~text
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
ipv6.hlim == 255
~~~

Type 135 is **NS**; Type 136 is **NA**; Types 133/134 are **RS/RA**, governing router discovery/default routes rather than neighbor address resolution; Type 2 is **Packet Too Big**, used for PMTUD, not ND resolution.

Reading an NS/NA:

| Field | Question |
| --- | --- |
| IPv6 source/destination | Which host sent NS; which multicast/unicast address received it? |
| Target Address | Which IPv6 address is being resolved/probed? |
| SLLAO/TLLAO | Are source/target link-layer MAC options present and what are their values? |
| IPv6 Hop Limit | Does it match on-link ND requirements? |
| Ethernet source/destination | Did the packet traverse the right VLAN/interface? |
| NA Solicited/Override flags | How is the receiver instructed to update its cache? |
| Timing | Does an NA answer the NS before NUD transitions to FAILED? |

IPv6 check example:

~~~bash
ip -6 route get 2001:db8:100::80
ip -6 neigh show to fe80::1 dev eth0
ping -6 -n -c 3 -I eth0 fe80::1
~~~

Pinging is **active** and may be filtered by routers; use only when authorized. Some `ping` versions require zone ID syntax **fe80::1%eth0** or interface binding via **-I eth0**. A link-local IPv6 address without an interface is ambiguous; verify tool syntax.

**Never block all ICMPv6** as a test: doing so breaks ND, RA, and PMTUD. IPv6 firewall rules must be evaluated by type/code/threat model, never opened or shut wholesale.

## 13. Wrong Routes Can Make Syntactically Valid ARP Target the Wrong Host

Suppose a Linux host has **192.0.2.10/24** and a real gateway **192.0.2.1**, yet an unintended static route exists:

~~~text
203.0.113.80 dev eth0 scope link
~~~

The kernel may treat **203.0.113.80 as on-link** and attempt to ARP directly for it on `eth0`, even though the server is remote. Result:

~~~text
ip -4 route get 203.0.113.80
→ 203.0.113.80 dev eth0 src 192.0.2.10

ip -4 neigh show
→ 203.0.113.80 dev eth0 INCOMPLETE or FAILED
~~~

**Do not conclude gateway 192.0.2.1 is broken**, because this flow isn't even using that gateway. Inspect static routes, prefix lengths, policy routing, and configuration sources. Fix routes only after confirming intended topology and preparing a rollback.

Conversely, a host with the right route whose router answers ARP yet lacks a WAN route shows neighbor **REACHABLE** while TCP connections still time out. Neighbor success only validates the immediate hop.

## 14. Network Namespaces, Containers, and VRFs: Same Addresses, Different Tables

On Linux, each network namespace has **its own interfaces, routes, and neighbor tables**. A container/pod using `veth` may pass through a bridge, CNI, and NAT before reaching host `eth0`. Running commands in the host namespace may not observe the neighbor entries the app uses.

~~~text
Container namespace
  veth0 (pod IP)  →  host veth peer
                        |
                    Linux bridge / CNI
                        |
                    node uplink / VLAN
                        |
                     L2 gateway
~~~

Read-only host overview when authorized:

~~~bash
ip netns list
ip -d link show
ip -4 route show
ip -6 route show
ip neigh show
~~~

For a known, authorized named namespace, typical syntax:

~~~bash
sudo ip netns exec labns ip -4 route get 203.0.113.80
sudo ip netns exec labns ip neigh show
~~~

**labns** is purely illustrative. Container runtimes/Kubernetes do not always register named namespaces in `ip netns`; do not infer there are no namespaces if `ip netns list` is empty. Inspecting process namespaces must follow container/orchestrator authorization workflows; never enter unauthorized workload namespaces.

**VRFs and policy routing** also alter route and neighbor lookups. A process bound to a VRF or packets carrying an fwmark may follow a different path than a default shell lookup. Run route lookups in the exact flow context, source address, and rules before identifying the neighbor target.

## 15. VLANs, Bridges, and Bonding: Where Does L2 Live?

When a host uses VLAN interfaces or a Linux bridge, **the interface holding the IP** may be `vlan120`/`br0` rather than physical `eth0`:

~~~bash
ip -d link show
bridge link show
bridge vlan show
bridge fdb show
ip -s link show
~~~

| Component | Role | Indicators to Inspect |
| --- | --- | --- |
| 802.1Q VLAN interface | Separates broadcast domains by VLAN ID | Correct VID, trunk allowed VLANs, native VLAN |
| Linux bridge | Forwards frames across bridge domain | Which ports belong to bridge, VLAN filtering, state |
| Bridge forwarding database (FDB) | Maps MAC → bridge port | Which port learned gateway MAC, learning/aging |
| Bond/team | Aggregates or provides failover across NICs | Active slave, LACP/port-channel, and switch mapping |
| veth/tap | Connects namespaces/VMs | Correct peer, bridge port, overlay policy |
| Switch port security/DAI | May filter unauthorized ARP/MACs | Drop counters, bindings, and trust policy |
| VXLAN/EVPN overlay | L2 over IP underlay | VNI, VTEP, MAC learning/ARP suppression |

**Neighbor tables differ from FDBs**:

- **Neighbor table** on a host maps **next-hop IP → MAC** per interface.
- **Bridge FDB** maps **MAC → bridge port** to forward frames.
- An FDB can have the gateway's MAC learned cleanly while an IP neighbor stays `FAILED` if ARP/ND replies are filtered before reaching the host.
- A neighbor entry can hold the right MAC while frames exit the wrong VLAN/port or hit MAC aging/overlay issues and still fail TCP.

Never diagnose from a single table. If the host sends ARP Requests yet the gateway never sees them, verify the broadcast domain and frame forwarding path. If the gateway receives Requests and sends Replies yet the host misses them, examine the Reply path, switch MAC tables, and port security.

## 16. Proxy ARP and Proxy NDP: The Responder May Not Be the Final Host

**Proxy ARP** lets a router/device answer ARP for another entity's IP per policy, drawing frames to the proxy. **Proxy NDP/NA** works similarly in certain IPv6 designs, with its own configuration conditions.

Example:

~~~text
Host A asks ARP: Who has 192.0.2.20?
Gateway R replies: 192.0.2.20 is-at MAC-R
Host A sends frame to MAC-R
R routes packet elsewhere if policy/routes permit
~~~

Seeing an ARP Reply from the gateway's MAC instead of host `192.0.2.20`'s MAC **does not automatically mean duplicate IP**. It may be intentional proxy ARP, a VPN, router HA, or an L2 security device. Cross-check routes, IP ownership, ARP policy, and live traffic.

Conversely, **misconfigured proxy ARP** can trick a host into thinking remote IPs are on-link, misdirecting traffic or creating asymmetric paths. Never turn off proxy ARP/NDP immediately upon seeing it, as it may be part of a valid design.

## 17. Duplicate IPs, Gratuitous ARP, and MAC Flapping

When two devices use the same IPv4 in one broadcast domain, hosts may receive ARP Replies from **two MACs** or see the neighbor entry flip back and forth. Signs:

~~~text
10:00:01 ARP Reply 192.0.2.20 is-at 02:00:5e:00:53:20
10:00:03 ARP Reply 192.0.2.20 is-at 02:00:5e:00:53:21
Neighbor cache for 192.0.2.20 flips MAC during the fault window
Some TCP sessions go to the wrong MAC and fail
~~~

Valid exceptions exist: **VRRP/HSRP-style virtual IPs**, gateway failovers, MAC moves across ports, proxy ARP, or active load balancers. Verify inventory, MAC vendors, switch ports, HA event logs, and change history.

In IPv6, **DAD failures** and **unsolicited NAs** can indicate address ownership conflicts or moves, whereas gateway NUD `FAILED` is a separate question. Do not flush neighbor caches to "hide" duplicate IPs; flushing just forces Linux to re-learn whichever MAC answers first, making failures even more erratic.

## 18. ARP Flux on Multi-Interface Hosts and Source Addresses

A Linux host with two NICs connected to overlapping or shared subnets can exhibit **ARP flux**: one interface replies to ARP for an IP configured on another interface depending on kernel policy and topology. This causes switches or peer neighbor caches to learn unexpected MAC mappings.

**Read-only** parameters for investigating IPv4 ARP behavior:

~~~bash
sysctl net.ipv4.conf.all.arp_ignore
sysctl net.ipv4.conf.all.arp_announce
sysctl net.ipv4.conf.eth0.arp_ignore
sysctl net.ipv4.conf.eth0.arp_announce
sysctl net.ipv4.conf.all.rp_filter
~~~

Effective behavior depends on Linux version, `all`/`default`/interface combinations, and kernel rules; never blame a single sysctl blindly. **`rp_filter`** controls IP reverse-path filtering, not ARP resolution; it can drop IP packets even after ARP succeeds. When ARP Replies reach the host yet TCP still fails, check routing/source selection, reverse-path filtering, asymmetric paths, and firewalls.

**Do not run `sysctl -w`** to alter `arp_ignore`/`arp_announce`/`rp_filter` without understanding the multi-homing, HA/anycast, VRF design, and change control policies.

## 19. When Is STALE Harmless and When Is FAILED Worth Investigating?

A common mistake is reading **STALE** as "the peer is dead." In reality, `STALE` means the neighbor **has a previously learned MAC**, though the kernel lacks recent reachability confirmation. When the host sends new traffic, the kernel can immediately use the cached MAC and transition through `DELAY`/`PROBE` if no upper-layer confirmation arrives.

Example:

~~~text
T0: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 REACHABLE
T1: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 STALE
T2: Host sends TCP SYN to 203.0.113.80 via gateway
T3: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 DELAY
T4: Host receives confirmation per NUD → REACHABLE
T5: TCP connection succeeds
~~~

This can be completely normal. Do not page or raise alerts simply because `STALE` counts are high. Conversely:

~~~text
T0: Neighbor gateway 192.0.2.1 INCOMPLETE
T1: Host sends multiple ARP Requests, receives no Reply
T2: Neighbor 192.0.2.1 FAILED
T3: Off-link TCP SYNs do not hit the wire framed to gateway MAC
~~~

This sequence warrants investigating **next-hop resolution**, though it still does not identify whether the fault lies on the host, VLAN, gateway, switch, ACL, or capture setup.

**PERMANENT does not mean better than REACHABLE**: a static entry can retain a stale MAC after failover and cause an extended outage. **FAILED does not mean permanent**: the entry can be retried on subsequent traffic depending on kernel/timers.

## 20. ARP/ND Filtering, First-Hop Security, and Security Pitfalls

Layer 2 security controls protect networks yet can inadvertently drop legitimate ARP or ND:

| Mechanism | Potential Impact | Evidence to Collect |
| --- | --- | --- |
| Dynamic ARP Inspection (DAI) | ARP sender IP/MAC mismatches binding; replies dropped | DAI violation counters, DHCP snooping bindings, port trust |
| Port security / MAC limit | Frames from new MACs dropped | Switch violations, interface state, learned MACs |
| VLAN filtering / trunk | ARP broadcast or IPv6 multicast never reaches link | Port VLAN membership, trunk allow list, captures on both ports |
| RA Guard | Router Advertisements blocked | Router Lifetime, RA source, RA Guard drop counters |
| ND inspection / IPv6 ACL | NS/NA or critical ICMPv6 blocked | ICMPv6 Types 135/136, ingress/egress policies |
| Multicast snooping/MLD handling | Solicited-node multicast fails to reach neighbor | Switch bridge/MLD state, captures at router and client |
| Host nftables/iptables/ebtables | Frames or packets filtered at hook/netfilter policy | Rule counters/logs, hook point, device/namespace |
| Overlay ARP suppression | ARP proxied within EVPN/VXLAN fabric | EVPN route/MAC-IP bindings, VTEP/VRF state |

If devices use hardware offloading/switching, host captures may miss frames even when switch counters show forwarding. Know where the sensor sits. Never attribute a user outage to an uncorroborated **DROP ARP/ND** log without matching VLAN/port/IP/MAC/timestamp.

**Never disable DAI, RA Guard, firewalls, or IPv6 ND filtering globally** as a "quick test." Review intended configs, rule matches, and minimal approved exceptions, keeping rollback steps and control tests ready. Security changes can affect every host in the VLAN.

## 21. Using Counters to Separate Link Failures from Neighbor Resolution Failures

Read-only commands on a Linux host:

~~~bash
ip -s link show dev eth0
ethtool eth0
ethtool -S eth0
ip neigh show dev eth0
~~~

**ethtool** may not be installed, and counter names/meanings depend on driver/NIC. Take **before and after** snapshots around the fault window, calculate deltas, and align with app failure times:

- Rising RX/TX errors or drops hint at NIC/driver/queue issues, yet remain **aggregate counters** and do not show which ARP Request disappeared.
- **Carrier down** or interface flapping points to link issues rather than routing/DNS.
- Broadcast/multicast drops on a switch/bridge can explain ARP/NS failing to reach neighbors.
- Host receiving an ARP Reply yet staying `FAILED` can stem from stack drops, MAC/target mismatches, or capture timing; inspect rule counters and packet fields.
- If ARP/NS/NA work on both sides and the neighbor is `REACHABLE`, shift focus to **IP forwarding, firewalls, routing, TCP, and the application**.

**Do not use a cumulative counter accumulated over an entire day to blame a 10-second incident.** Record deltas during an active test and compare against a control host on the same VLAN or another target.

## 22. Correlating Packets at Both Ends Before Pinpointing Where Loss Occurs

~~~text
Linux client (C1: eth0)
    |
    v
Access/trunk switch or Linux bridge
    |
    v
Gateway/router (C2: VLAN interface)

C1: Did it send ARP Request / IPv6 NS with the right target?
C2: Did it receive that Request / NS?
C2: Did it send ARP Reply / IPv6 NA?
C1: Did it receive the Reply / NA?
Neighbor table: Did state change at the exact time?
~~~

| C1 Client | C2 Gateway | Next Investigation Focus |
| --- | --- | --- |
| No Request/NS | Nothing | C1 routing/cache/filter/source/interface; was capture point right? |
| Request/NS present | No Request/NS | VLAN, bridge, switch port, L2 forwarding, capture miss |
| Request/NS present | Received Request/NS, no Reply/NA | Gateway IP/interface, ARP/ND policy, address ownership |
| Request/NS present | Sent Reply/NA, client missed it | Return L2 path, DAI/port-security/ACL, capture quality |
| Request and Reply/NA both sides | Neighbor REACHABLE | Move to routing, firewall, TCP/TLS/HTTP |

Conclusions hold only when **filters are right, capture points are right, capture drops are negligible, clocks align, and no proxy/overlay alters visibility**. Microsecond clock sync is not required just to verify whether an ARP Request reached the gateway, though comparing one-way delays requires tracking **clock offset and uncertainty**.

### Minimum Controlled Test Window

1. Record ISO 8601 timestamps with timezone on both client and gateway.
2. Record the **route lookup** to the real target IP and confirm the ARP/ND target.
3. Take an **ip neigh** snapshot before the test.
4. Capture bounded ARP/ICMPv6 on both sides as authorized.
5. Run **one** small authorized app operation or ICMP probe per policy.
6. Record post-test neighbor state, capture packet counts/drops, and policy logs.
7. Compare against a working control flow on the same link or another gateway.

**Do not filter captures exclusively for an off-link server IP and overlook ARP:** the ARP target is **the gateway**, not the remote server. Similarly, the IPv6 NS target is the on-link **fe80:: next hop**.

## 23. Scenario A — Missing ARP Reply from Default Gateway

**Illustrative context:** Linux C has `192.0.2.10/24`, `default via 192.0.2.1 dev eth0`, DNS works from cache, yet TCP to `203.0.113.80` times out.

~~~text
ip -4 route get 203.0.113.80:
  203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10

ip -4 neigh show to 192.0.2.1 dev eth0:
  192.0.2.1 dev eth0 FAILED

Client PCAP:
  ARP who-has 192.0.2.1 tell 192.0.2.10, repeated
  No ARP Reply during measurement window
~~~

**Immediate observed mechanism:** The client cannot resolve the next-hop MAC to send Ethernet frames; this fails **before the TCP handshake**, not in TLS certificate validation.

**Next steps:** Capture on the gateway to check whether Requests arrive and Replies leave; verify VLAN/trunk, switch DAI/port-security, gateway interface, and capture drops. Client PCAP alone cannot prove "the switch dropped ARP." If the gateway does not hold `192.0.2.1` on this VLAN, check route/gateway configuration.

## 24. Scenario B — Wrong VLAN on a Switch Port

**Context:** Two laptops share `192.0.2.0/24`. H1 works; H2 has link `UP` and right routes yet gateway neighbor stays `FAILED`. Capture on H2 shows continuous ARP Requests, which the gateway never sees.

**Additional evidence:** H2's switch port is assigned to VLAN 121 while gateway `192.0.2.1` sits in VLAN 120, or an uplink trunk omits VLAN 120. ARP broadcasts stay confined to their broadcast domain and never reach the router.

**Conditional remediation:** Once inventory and VLAN/trunk policy confirm, adjust the specific port or trunk with approval; re-verify ARP Reply, neighbor state, routes, and app TCP. Never hardcode static neighbor MACs to mask a VLAN mismatch.

## 25. Scenario C — IPv6 Has RA and Global Address, Yet Gateway ND Fails

**Context:** Host has `2001:db8:20:1::10/64` and `::/0 via fe80::1 dev eth0`. It receives Type 134 RA and DNS AAAA records, yet cannot reach off-link IPv6 targets.

~~~text
ip -6 route get 2001:db8:100::80:
  2001:db8:100::80 via fe80::1 dev eth0

ip -6 neigh show to fe80::1 dev eth0:
  fe80::1 dev eth0 FAILED

Client capture:
  ICMPv6 NS target fe80::1, no matching NA seen
~~~

**Mechanism:** Learning a default router via RA is **separate** from resolving that router's link-layer address via NS/NA. Global addresses and default routes are unusable if the host cannot resolve `fe80::1`'s MAC. Inspect NS/NA at the router, IPv6 multicast handling, ICMPv6 filters, and interface/zone bindings. Do not delete AAAA records or swap the gateway to a global IPv6 by guesswork.

## 26. Scenario D — Route Marks an External Server as On-Link

**Context:** An administrator adds host route `203.0.113.80 dev eth0 scope link`, though the server sits off-LAN. Linux creates neighbor entry **203.0.113.80 FAILED** instead of **192.0.2.1**.

**Mechanism:** Routing picks the wrong ARP target; the gateway would still answer ARP if queried for its IP, yet this flow bypasses the gateway. Fix the route/prefix **per intended topology** after checking policy; verify `route get` and ARP target before and after.

Never conclude "server 203.0.113.80 doesn't answer ARP so it's dead": an off-link server **has no obligation** to answer ARP broadcasts from the client's subnet.

## 27. Scenario E — Duplicate IP Causes Neighbor MAC to Flip Constantly

**Context:** Two devices share `192.0.2.20` in the VLAN. ARP Replies alternate between two MACs; Linux overwrites its cached MAC on new arrivals, making TCP erratic.

**Isolation:** Record ARP sender MAC/IP, Ethernet source, switch learned ports, DHCP/static inventory, and HA/virtual MAC policies. If the second responder is an authorized proxy ARP or HA pair, dual MACs may be expected; confirm configuration before calling it a duplicate IP.

**Never "fix"** by pushing permanent ARP entries onto every client without resolving IP ownership: doing so hides conflicts and breaks legitimate HA failovers.

## 28. Scenario F — Proxy ARP Makes Gateway Answer for Remote IPs

**Context:** A host has a broader on-link route than originally designed; ARP Requests for `192.0.2.20` receive Replies from the router's MAC rather than the target host's MAC.

**Two hypotheses:** Either **intended proxy ARP** forwarding to another branch, or misconfigured proxy ARP pulling traffic to the wrong router.

**Verification:** Capture source MAC and interface of the Reply, router ARP/routing policy, IP inventory, and packet forwarding after the host sends frames. If ARP Replies succeed yet TCP still fails, check routing or return paths behind the proxy. Never disable proxy ARP without understanding its purpose.

## 29. Scenario G — Container Sees Different Neighbors from Host

**Context:** A containerized Linux app times out reaching a backend, while the host runs the same request cleanly. Host `eth0` shows gateway neighbor `REACHABLE`.

**Investigation:** The container may use a `veth`, CNI overlay, and a different next hop:

~~~text
Container namespace: default via 10.244.2.1 dev eth0
Container neighbor: 10.244.2.1 FAILED
Node namespace: default via 192.0.2.1 dev ens192
Node neighbor: 192.0.2.1 REACHABLE
~~~

**Assessment:** A `REACHABLE` host neighbor **does not prove** the container's `veth`/bridge/virtual gateway works. Measure inside the process's namespace, map the `veth` peer/bridge, check CNI policy/ARP suppression, and compare captures across each boundary. Containers may use SNAT; server-side capture filters must account for the translated tuple.

Do not wipe CNI rules or restart the entire node to test before isolating the failing segment.

## 30. Scenario H — Neighbor STALE While HTTPS Works Normally

**Context:** Linux C has the right default route and gateway neighbor in `STALE`. Users access HTTPS normally.

~~~text
192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 STALE
curl to api.example.test returns HTTP 200
Kernel transitions entry through DELAY/REACHABLE with traffic
~~~

**Conclusion:** `STALE` only means no recent reachability confirmation; it **is not an incident**. Do not flush the ARP/neighbor cache to force `REACHABLE`. Live TCP connectivity and state progression are what matter.

## 31. Scenario I — Old Static MAC After Gateway Failover

**Context:** The active gateway fails over to a new unit with a new MAC, yet a Linux host still holds a **PERMANENT** neighbor entry pointing to the old MAC. Interface is `UP`, route is valid, and Internet TCP times out.

**Candidate immediate mechanism:** The host sends frames to a MAC no longer serving the gateway. Check:

- Was the static entry configured intentionally?
- Does the router use a fixed HA/VRRP virtual MAC or a new physical MAC?
- Which port holds the old MAC in the switch FDB?
- Did the new gateway emit gratuitous ARP/unsolicited NA, and did the host receive it?
- Is a security policy blocking MAC moves?

If the static entry is confirmed obsolete, update **only that entry via the configuration owner** under change control; do not flush all neighbor tables or disable HA.

## 32. Scenario J — ARP Resolves, Yet TCP Is Blocked by Firewall

**Context:** The Linux host shows next hop `192.0.2.1 REACHABLE`, ARP Request/Reply show the right MAC, and TCP SYN to `203.0.113.80:443` is sent. A firewall logs `DROP` matching the tuple/time.

**Conclusion:** The fault lies **after L2 resolution**, in firewall/routing/policy per evidence—not an ARP issue merely because the app timed out. If a firewall replies with RST, distinguish `REJECT` from `DROP`; if an RST carries the server's IP, do not assume the server sent it.

**Correct action:** Verify intended policy, change history, packet counters, NAT/state, and target service; propose an approved rule fix. Increasing ARP retries, changing gateway MACs, or editing DNS will not resolve a firewall drop.

## 33. Scenario K — IPv6 ND Works, Yet Default Router Advertisement Is Missing

**Context:** A Linux host pings its router's link-local `fe80::1`; neighbor `fe80::1` is `REACHABLE`, yet no `::/0` route exists. Global addresses came from static config or older prefix info.

**Assessment:** ND **MAC/neighbor resolution** can still work when **no default router is learned via RA**. Inspect Router Lifetime, `accept_ra` policy, forwarding, RA Guard, and other routes/policies:

~~~bash
ip -6 route show default
ip -6 route show proto ra
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.forwarding
~~~

On Linux, when forwarding is enabled, `accept_ra` typically stops processing RAs like a host. Setting `accept_ra=2` has special semantics to accept RAs alongside forwarding, **yet changing this is appropriate only when design and security permit**. Do not inject a static default route just to hide the symptom without finding why RAs are missing.

## 34. Distinguishing Layer 2 Faults from DNS, TCP, TLS, HTTP, and gRPC

| Symptom | Quick Check | Main Direction After Evidence |
| --- | --- | --- |
| DNS returns IP, off-link TCP times out | `route get` and gateway neighbor | ARP/ND if `FAILED`; firewall/route if `REACHABLE` |
| On-subnet ping works, Internet fails | Neighbor target of default gateway, `::/0` | Gateway route/NAT/policy or gateway ND |
| ARP Reply valid, server TCP 443 silent | Two-ended SYN/ACK, firewall/conntrack | TCP path and service |
| TCP handshake works, TLS certificate error | SNI/SAN/CA/TLS logs | TLS trust/policy, do not blame ARP |
| TCP/TLS healthy, HTTP 503/429 | Proxy/backend logs, request ID | App capacity/ACL or upstream |
| Large HTTP download hangs, small ones pass | TCP SEQ/ACK, rwnd, PMTU ICMP | MTU, receiver backpressure, congestion |
| gRPC deadline while HTTP/2 connection stays up | Stream/deadline logs, upstream tracing | App/gRPC flow control and backend |
| IPv6-only fails, IPv4 works | RA/ND/`::/0`, IPv6 route/ACL/PTB | IPv6 first hop, route, PMTU |

**Never conclude "DNS is broken" when external IPs fail** if name resolution already returned valid answers and routing/neighboring is where traffic stops. Conversely, `REACHABLE` ARP does not guarantee a healthy DNS resolver, TCP listener, or TLS chain.

### "Network is unreachable" vs. "Host is unreachable"

Applications/Linux may report **ENETUNREACH**, **EHOSTUNREACH**, timeouts, or immediate connect errors. They are useful clues, yet depend on routes, neighbor states, socket timing, protocol, and kernel. **Never cite a lone error string as proof** of which hop dropped packets. Correlate **route lookup**, neighbor states, and PCAPs at the exact time:

- No matching route: investigate **routing** before ARP/ND.
- Route via gateway yet `FAILED` neighbor: investigate **first-hop resolution**.
- Valid route and neighbor yet SYN retries: investigate **L3/L4 path**, firewall, or server.
- TCP established, TLS errors: move to **TLS/application**.

## 35. Layer-Aligned Decision Workflow

~~~mermaid
flowchart TD
    A["App times out / cannot connect"] --> B["Read real DNS IP and route get for source/namespace"]
    B --> C{"Valid route exists?"}
    C -->|No| D["Check IP/prefix, policy routes, gateway/VRF"]
    C -->|Yes| E["Identify on-link IP or next-hop IP"]
    E --> F["Read ip neigh in right dev/namespace"]
    F --> G{"Neighbor state and MAC look valid?"}
    G -->|"INCOMPLETE/FAILED"| H["Capture ARP/NS-NA on client and gateway"]
    G -->|"REACHABLE/STALE"| I["Check frame/forward path, TCP, firewall"]
    H --> J{"Where did Request/NS and Reply/NA go?"}
    J --> K["Isolate VLAN/bridge, policy, gateway, capture drop"]
    I --> L["Cross-check DNS/TCP/TLS/HTTP/gRPC and logs"]
    D --> M["Compare healthy control host and intended config"]
    K --> M
    L --> M
    M --> N["State mechanism, plus root cause if evidence suffices"]
    N --> O["Approved change, rollback, and re-measure"]
~~~

**12-Step Operational Checklist:**

1. **Define scope:** host, VLAN, interface, subnet, namespace, IPv4/IPv6, timestamp, app error, and frequency.
2. **Confirm real IP:** DNS A/AAAA, URL/hostname, protocol/port, source IP, proxy/VPN.
3. **Inspect interface:** `UP`/`LOWER_UP`, carrier, MAC, IP/prefix, VLAN, RX/TX/error/drop counters.
4. **Run route get:** on-link target vs. next-hop gateway; right interface/source/VRF/policy.
5. **Read ip neigh:** **exact** IP entry in the **right dev/namespace**, MAC, flags, NUD state.
6. **Record state transitions:** `INCOMPLETE`/`PROBE`/`FAILED` vs. `STALE`/`DELAY`/`REACHABLE` during the fault.
7. **Capture ARP or NS/NA:** request target, reply MAC, VLAN, source/destination, timestamps.
8. **Cross-check both ends:** host↔gateway; any capture drops, offloads, or VLAN handling?
9. **Check security/network counters:** DAI, RA Guard, bridge, VLAN/trunk, port security, host firewall.
10. **Rule out route/proxy IP conflicts:** wrong prefix/route, proxy ARP, duplicate IP, HA MAC move, CNI namespace.
11. **Advance above L2:** TCP handshake/ACK, firewall, DNS resolver, TLS/HTTP/gRPC logs.
12. **Conclude/remediate:** state direct evidence and root cause if known; apply minimal approved fix and verify.

## 36. Safe Changes and Acceptance Criteria

| Possible Remediation | When to Consider | Risk of Blind Changes |
| --- | --- | --- |
| Fix prefix/route | `route get` shows wrong next hop/on-link vs. design | Breaks all traffic through host/VRF |
| Fix VLAN/trunk/bridge port | Captures/counters confirm frames cross wrong domain | Impacts all endpoints on that VLAN |
| Adjust DAI/ND policy | Legitimate ARP/NS/NA blocked per timestamped rule | Exposes spoofing risk if opened too broadly |
| Resolve duplicate IP ownership | Two devices actually hold the same IP | Can break HA/virtual IPs if misidentified |
| Adjust proxy ARP/NDP | Proxy policy violates intended topology | Breaks designed reachability |
| Fix static neighbor entry | Static MAC no longer owns next hop | Breaks failover or expected static routing |
| Fix CNI/namespace/VRF route | Container flow hits wrong next hop | Impacts other workloads on the node |
| Update firmware/driver/link | Verified physical/driver fault | Drops links or alters stack behavior |

**Avoid before obtaining evidence:** `ip neigh flush all`, pushing bulk static MACs, disabling IPv6/ARP inspection, editing default routes directly, bouncing interfaces down/up, restarting networking, flushing iptables/nftables, raising ARP probe counts, or mass-restarting containers. These actions disrupt active users and destroy diagnostic state.

**Acceptance does not stop at REACHABLE.** Verify:

- `route get` to the **real destination** picks the expected next hop, source, and interface.
- ARP Reply or IPv6 NA reaches the host, neighbor MAC stays consistent, and state does not drop to `FAILED` under normal traffic.
- Forward/return frames traverse the expected VLAN, bridge, and NAT/VRF if designed.
- TCP handshakes to **the failing application** succeed; TLS/HTTP/gRPC return expected statuses.
- Under HA/multi-gateway setups, test failover, gratuitous ARP/NA, and neighbor refresh per procedure.
- Post-fix, affected hosts recover; error rates, latency, and logs/counters remain healthy.

## 37. Neighbor Resolution Incident Report Template

~~~text
Incident ID, investigator, ISO 8601 timestamp + timezone:
User symptom, host/VLAN/namespace scope:
Application, hostname, A/AAAA, destination IP:port, protocol:
Source IP/MAC, interface/zone, IPv4/IPv6, OS/kernel:
IP/prefix, route get, actual gateway/next hop:
Namespace/VRF/VLAN/bridge/bond/tunnel topology:
Neighbor target IP, dev, lladdr, flags, NUD state:
State transitions before/during/after incident:
ARP Request/Reply or ICMPv6 NS/NA type/target/MAC:
RA/Router Lifetime/DAD if IPv6:
PCAP C1/C2 capture points, filters, capture drops, timestamps:
Switch port/VLAN/trunk/DAI/RA Guard/ND policy counters:
IP ownership, proxy ARP, HA virtual MAC, duplicate IP checks:
Link/interface errors, RX/TX, MAC/FDB learning:
TCP SYN/SYN-ACK/RST, TLS/HTTP/gRPC, and request ID:
Comparison with healthy control host and on-subnet connection:
Hypotheses, disconfirming evidence, confidence level:
Direct mechanism and verified root cause (if established):
Approved change, rollback, acceptance results:
Owner for ongoing monitoring and prevention:
~~~

**Cautious conclusion sample with client-only PCAP:**

> "Linux C has a default route via 192.0.2.1 on eth0. Gateway neighbor transitioned INCOMPLETE→FAILED; capture on C shows ARP Requests to 192.0.2.1 with no Reply seen. This proves C failed to resolve the gateway MAC. Evidence is insufficient to blame the switch or gateway; router captures, VLAN checks, and policy/drop counters are required."

**Conclusion sample with two-sided captures and policy logs:**

> "During the fault window, C sent ARP Requests for the right target over VLAN 120; switch ingress recorded the request. The DAI policy on the uplink port incremented violation counters matching the sender IP/MAC, while the router never received the request. After verifying capture fidelity, bindings, and port trust, the direct mechanism is isolated to DAI dropping ARP. Root cause of the binding/trust mismatch requires config and change-history review."

## 38. Self-Study Exercises and Answer Hints

### Exercise 1 — ARP Target for a Remote Server

Linux `192.0.2.10/24` has `default via 192.0.2.1 dev eth0`. When connecting to `203.0.113.80`, which IP should the host ARP for?

**Hint:** ARP for **192.0.2.1**, the on-link IPv4 next hop. The packet's IP destination remains **203.0.113.80**.

### Exercise 2 — On-Link Destination

Linux `192.0.2.10/24` connects to `192.0.2.20`; route lookup returns `dev eth0` with no `via`. Which IP needs a neighbor entry?

**Hint:** Query **192.0.2.20** directly since routing treats it as on-link, unless proxy ARP is in play by design.

### Exercise 3 — Is STALE Lost Connectivity?

`ip neigh` shows gateway `192.0.2.1 STALE`, yet HTTPS succeeds. Should you flush the neighbor cache?

**Hint:** **No.** `STALE` simply means no recent reachability confirmation, not `FAILED`. Observe live data and state transitions.

### Exercise 4 — NUD FAILED

Gateway neighbor moves `INCOMPLETE→FAILED`; client PCAP shows repeated ARP Requests and zero Replies. Can you claim the router received them and refused to answer?

**Hint:** **Not yet.** You need captures or counters on the gateway/switch to know whether Requests reached the router; never assign blame from a client PCAP alone.

### Exercise 5 — Both Ends See Reply

Client and gateway both show proper ARP Replies and `REACHABLE` neighbor state, yet TCP/443 to the server times out. Which layer comes next?

**Hint:** Routing/IP forwarding, firewalls/NAT, TCP SYN/SYN-ACK/return path, and the server listener. ARP finished resolving the immediate hop.

### Exercise 6 — IPv6 Link-Local Next Hop

IPv6 route output: `2001:db8:100::80 via fe80::1 dev eth0`. Which address's MAC must ND resolve, and why record the interface?

**Hint:** Resolve the MAC of **fe80::1 on eth0**. Link-local addresses are scoped strictly to a link, so interface/zone is mandatory to identify the exact next hop.

### Exercise 7 — Type 135 and Type 136

In Wireshark, ICMPv6 Type 135 targeting `fe80::1` leaves the host, and the router emits Type 136. What are their roles?

**Hint:** **NS** queries which neighbor holds that IPv6 address; **NA** announces/replies with neighbor info. Do not confuse them with RS/RA Types 133/134.

### Exercise 8 — DAD vs. NUD

Linux marks the interface's global address `dadfailed`, while gateway `fe80::1` stays `REACHABLE`. Can you call this a gateway NUD failure?

**Hint:** No. **DAD** checks whether the host's own IPv6 address conflicts; **NUD** checks neighbor reachability. Investigate IP ownership/DAD and source addresses separately.

### Exercise 9 — RA Fails to Install Default Route

The host pings `fe80::1` and gateway neighbor is `REACHABLE`, yet no `::/0` route exists. What else must be checked?

**Hint:** Router Advertisement/Router Lifetime, Linux `accept_ra`/forwarding, RA Guard, or static/policy routes. NS/NA working does not guarantee default router learning.

### Exercise 10 — Wrong On-Link Route

App targets `203.0.113.80`, `ip route get` returns `203.0.113.80 dev eth0 scope link`, and neighbor `203.0.113.80` goes `FAILED`. What should you suspect first?

**Hint:** **A misconfigured route/prefix/policy or unintended `onlink` flag**, making Linux ARP directly for a remote server. Do not blame gateway `192.0.2.1` when the flow isn't using it.

### Exercise 11 — Wrong VLAN

Client C emits ARP Requests that router R never sees; switch logs show C's port in VLAN 121 while the gateway is in VLAN 120. How should this be fixed?

**Hint:** Verify intended port membership and trunk allow lists, then set the right VLAN with approval. Do not add static MACs to bridge across separate broadcast domains.

### Exercise 12 — Two MACs Answering One IP

ARP Replies for `192.0.2.20` arrive from two MACs; is duplicate IP confirmed?

**Hint:** Not yet. Distinguish real duplicate IPs from **proxy ARP, VRRP/HA, virtual MACs, or failover** using MAC ownership and switch port/change logs.

### Exercise 13 — PERMANENT Entry

The gateway failed over and changed MACs, yet a Linux host holds an old `PERMANENT` neighbor entry and loses WAN access. Why doesn't `PERMANENT` guarantee accuracy?

**Hint:** Static entries do not age out or refresh via dynamic NUD; the MAC becomes stale after failover. Fix that entry per intended config rather than flushing every host.

### Exercise 14 — Container Differs from Host

Linux host reaches the backend fine with `eth0` neighbor `REACHABLE`; a container on that host reports its namespace gateway `FAILED`. Contradiction?

**Hint:** No. Containers have separate routes, next hops, `veth`/bridges/CNIs, and neighbor tables. Measure in the process's namespace and inspect boundaries.

### Exercise 15 — Neighbor Table vs. Bridge FDB

Explain the difference between an `ip neigh` row and a `bridge fdb` row.

**Hint:** `ip neigh` maps **next-hop IP → MAC** for an interface/namespace; `bridge FDB` maps **MAC → bridge port** for frame forwarding. Either can be right while the other fails.

### Exercise 16 — IPv4 ARP vs. IPv6 ND

ARP Requests use Ethernet broadcast; what does standard IPv6 NS use to query a neighbor?

**Hint:** **IPv6 solicited-node multicast** and ICMPv6 Type 135, with local-link ND validation. Never use ARP for IPv6.

### Exercise 17 — Firewall Drops TCP After Neighbor Succeeds

Gateway ARP succeeds, neighbor is `REACHABLE`, and TCP SYN reaches the firewall, which logs `DROP` for the tuple. Should you raise ARP retries?

**Hint:** No. The direct mechanism has moved to **L3/L4 policy**. Inspect firewall rules, conntrack/NAT, source/destination, and paths—do not adjust ARP timers.

### Exercise 18 — ARP Flux on Dual-NIC Host

Linux has two NICs on the same subnet, and ARP Replies sometimes carry an unexpected MAC. What should you inspect before changing `arp_ignore` and `arp_announce`?

**Hint:** IP/prefixes, route/source selection, switch ports/MACs, topology, ARP captures, effective `all`/interface sysctls, and VRF/HA requirements. Changing sysctls requires approval as it can break multi-homing.

### Exercise 19 — IPv6-Only Failure

IPv4 TCP works; IPv6 has `default via fe80::1` yet TCP/443 fails. `ip -6 neigh fe80::1` is `REACHABLE`, and link-local ping to the gateway works. Enough to declare the IPv6 first hop broken?

**Hint:** Not yet. First-hop neighbor resolution shows evidence of working; check upstream IPv6 routing/return paths, ACLs, ICMPv6 PTB, SNI/AAAA endpoints, TCP/TLS, and proxies.

### Exercise 20 — Reading Evidence and Writing a Conclusion

You only have a client PCAP: ARP `who-has` gateway was sent three times with no Reply seen. Write one sentence that avoids blaming unmeasured devices.

**Hint:** "During the observation window, the client sent ARP Requests for the proper next-hop IP yet no ARP Reply appeared in the client PCAP, and the neighbor transitioned to FAILED. Gateway and switch Request/Reply observations plus capture/filter checks are needed before pinpointing where packets were lost."

## Key Takeaways

**On Linux, to inspect neighbor tables properly, trace routing first to identify the exact on-link next-hop IP, real interface, and network namespace.** IPv4 uses **ARP** and IPv6 uses **NS/NA**; a link-local default IPv6 gateway like **fe80::... dev eth0** is completely normal. **STALE is not FAILED**, `PERMANENT` does not guarantee a current MAC, and an absent entry is not automatically a bug. When neighbors show `INCOMPLETE`/`FAILED`, compare Requests and Replies at **two points** across VLANs/bridges/port security; when neighbors are `REACHABLE` yet apps still fail, move up to routing, firewalls, NAT, TCP, TLS, and HTTP/gRPC. Always record interfaces, IPs/prefixes, source/destination, route lookups, captures, neighbor transitions, and logs/counters over the same window. **Never flush caches, rewrite routes, disable first-hop security, or bounce networking by guesswork**; remediate only verified mechanisms with approval, rollback, and live application acceptance tests.
