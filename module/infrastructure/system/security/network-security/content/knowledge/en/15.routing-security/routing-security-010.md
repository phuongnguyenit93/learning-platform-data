# Routing Policy in Network Routing Security

**Routing policy** is the set of rules determining **which routes are learned, accepted, preferred, redistributed, advertised, aggregated, or rejected** across routers, routing domains, and networks. In **routing security**, policy does more than find reachable paths; it governs **how much routing information is trusted and how far it propagates**.

A route appearing in a routing table does not mean the organization approved it. For instance, an enterprise edge router might receive a prefix from a partner; accepting and re-advertising it improperly can divert traffic, break services, or turn the network into unintended transit carrying Internet traffic over an unprovisioned path.

In **SECURITY_NETWORK_SECURITY**, routing policy complements **firewalls, segmentation, VPNs, IDS/IPS, traffic monitoring, threat modeling, and cloud infrastructure**. Firewalls decide whether a flow may cross an enforcement point; routing policy decides which reachability data is trusted and which paths take shape. **Both are required** to build secure, operable, auditable networks.

This lesson delivers conceptual models, design rules, vendor-neutral examples, evidence reading, rollout scenarios, and test checklists. IP addresses and ASNs in examples are **documentation/lab data**, never production configurations to deploy verbatim.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **routing protocol**, **routing policy**, **route filtering**, and **packet filtering**.
2. Explain differences among **RIB, FIB, received routes, selected routes, and actually advertised routes**.
3. Design **import/inbound** and **export/outbound** policies aligned with trust boundaries.
4. Apply **least privilege**, prefix allowlists, prefix-length bounds, and route aggregation.
5. Understand common BGP attributes—**LOCAL_PREF, AS_PATH, MED, and communities**—without treating them as absolute path guarantees.
6. Explain route leaks, prefix hijacks, RPKI Route Origin Validation (ROV), and each measure's limits.
7. Control **route redistribution** across OSPF/IS-IS/BGP/static and VRF, cloud, and VPN domains.
8. Collect logs/counters, test changes, execute rollbacks, and respond to routing-policy incidents.

## 2. What Routing Policy Is and Is Not

A routing protocol like **BGP, OSPF, or IS-IS** defines how devices exchange or compute reachability. **Routing policy** dictates which information may enter/exit a domain, which routes take priority, and what conditions trigger rejection.

| Layer | Central Question | Example |
| --- | --- | --- |
| **Routing protocol** | How do routers learn and update route info? | BGP UPDATE, OSPF LSA, IS-IS LSP |
| **Routing policy** | Which routes are accepted, advertised, modified, or dropped? | Accept only default route from ISP; advertise only allocated prefixes |
| **Route selection** | Among available routes, which wins per path-selection rules? | BGP best path, route preference/administrative distance |
| **Forwarding** | To which next hop are real packets sent? | FIB/CEF/hardware forwarding |
| **Security ACL/firewall** | Is a forwarded flow allowed across a boundary? | Deny guest → management TCP/443 |

**Never confuse route filtering with traffic filtering.** A router may reject a route to network X yet still send packets to X via a default route. Conversely, a route may sit in the FIB while a firewall blocks traffic under access policies.

### 2.1. A Simple Example

An enterprise connects to an ISP and a VPN partner:

- **ISP:** enterprise needs only **default route 0.0.0.0/0**.
- **VPN partner:** needs only the contracted partner app subnet **10.40.20.0/24**.
- **Internal management network:** **10.10.90.0/24** must stay out of partner tables absent approved need.
- **Guest network:** needs Internet access without spreading internal management routes.

Routing policy at each boundary answers **whether these prefixes are learned and advertised**. Firewalls and authentication still decide **who can use those paths to connect**.

## 3. RIB, FIB, and the Journey of a Route

**RIB (Routing Information Base)** stores routes known/evaluated by algorithms and policies. **FIB (Forwarding Information Base)** holds selected forwarding entries programmed into the data plane. Exact table names, pipelines, and states vary by network OS.

```mermaid
flowchart TD
    N["Neighbor / static / IGP / BGP"]
    IN["Import policy:\nvalidate, permit, deny, set"]
    DB["Protocol route database\ne.g., BGP Adj-RIB-In"]
    PICK["Route selection:\nnext-hop, preference, best path"]
    RIB["Main RIB / routing table"]
    FIB["FIB / hardware forwarding"]
    OUT["Export policy:\nwhat gets advertised?"]
    PEER["Neighbor / other routing domain"]
    N --> IN --> DB --> PICK --> RIB --> FIB
    DB --> OUT --> PEER
    RIB -. "product-dependent" .-> OUT
```

*Simplified diagram: some routers run inbound policy before storing route data; BGP Adj-RIB-Out, export pipelines, route selection, and RIB management vary across vendors. Do not infer one fixed processing order for every platform.*

A route **received** from a neighbor is not guaranteed to:

- Be **accepted by import policy**.
- Have a **reachable** next hop.
- Win **best path** in BGP.
- Install in the **main RIB** if another protocol holds higher preference.
- Program into the **FIB** if hardware limits or forwarding errors arise.
- Be **permitted by export policy** for advertisement to another neighbor.

During triage, use exact status terms: **received**, **accepted**, **best**, **installed**, or **advertised**. Reading only the main routing table hides early policy rejections.

### 3.1. Longest-Prefix Match

When forwarding IP packets, routers pick the route with the **longest matching prefix** among eligible forwarding entries.

Example FIB entries:

```text
0.0.0.0/0       -> ISP
10.40.0.0/16    -> VPN-Partner
10.40.20.0/24   -> Internal-Firewall
```

Packets to **10.40.20.25** match **10.40.20.0/24**, which is longer than /16 and /0. Hence a rogue **more-specific** prefix can shift traffic even while a valid aggregate remains intact—making **prefix-length control** vital in routing policy.

## 4. Inbound Policy and Outbound Policy

### 4.1. Import/Inbound: Which Routes Do We Accept and Trust?

Import policy evaluates incoming route info. It typically inspects:

- Peer/neighbor and **trust relationship** (ISP, customer, partner, route reflector, route server, iBGP, IGP).
- Prefix and **prefix-length**.
- Next hop, origin AS, and validation data where applied.
- AS_PATH, communities, and route attributes.
- Route tags or VRF constraints.
- Next-hop reachability and session state.

**Example:** a stub enterprise wants only IPv4 default from its ISP. Inbound policy permits **exact 0.0.0.0/0** and rejects everything else. If it later requires a full Internet table, architecture, hardware capacity, and policy must be updated deliberately.

### 4.2. Export/Outbound: Which Routes May We Advertise?

Export policy governs **which networks you announce to a peer**. It forms a primary defense against **route leaks** and unintended transit.

For a non-transit enterprise:

- ISPs receive only public prefixes the enterprise **is authorized to announce**.
- Partners receive only internal subnets **permitted by contract and policy**.
- Guest, management, private cloud, or VPN ranges never leak to the public Internet.
- Default routes are not exported to arbitrary neighbors where doing so could attract transit.
- Routes **redistributed** into BGP still pass through export policy.

### 4.3. Asymmetric Policies by Direction

```mermaid
flowchart LR
    I["ISP / upstream"]
    EI["Inbound:\npermit default;\ndeny unexpected routes"]
    E["Enterprise edge"]
    EO["Outbound:\npermit only own prefixes;\nreject other routes"]
    P["Partner VPN"]
    PI["Partner import:\nallow 10.40.20.0/24"]
    PO["Partner export:\nallow approved application subnet"]
    I --> EI --> E
    E --> EO --> I
    P --> PI --> E
    E --> PO --> P
```

Build policies separately for **each direction**, never assuming "accepted inbound" implies "okay to re-advertise outbound."

## 5. Prefix-Lists, Route-Maps, and Match/Action Principles

A routing policy typically pairs two logic blocks:

- **Match:** prefix, mask length, ASN, community, tag, next hop, route type, or source.
- **Action:** accept/deny, set preference, set community, set metric, rewrite next hop, aggregate, or platform-supported operations.

Names include **prefix-list**, **route-map**, **route policy**, **policy statement**, **routing filter**, or equivalents, with syntax and ordering differing across vendors.

### 5.1. Exact Match vs More-Specific

Consider private range **10.20.0.0/16**:

| Condition | Example Matching Routes | Non-Matching Routes |
| --- | --- | --- |
| Exact **10.20.0.0/16** | 10.20.0.0/16 | 10.20.1.0/24 |
| **10.20.0.0/16** length /16–/24 | 10.20.0.0/16, 10.20.1.0/24 | 10.20.1.0/25, 10.21.0.0/16 |
| Exact **0.0.0.0/0** | IPv4 default only | All more-specific prefixes |
| Exact **::/0** | IPv6 default only | All more-specific IPv6 routes |

Many platforms use **ge/le** modifiers (e.g., /16 to /24), yet you must read exact **device semantics and inclusion logic**. In common syntax, **0.0.0.0/0 le 32** matches **every IPv4 prefix**—utterly different from **0.0.0.0/0 exact**—an easy typo breaking "default-only" intent.

### 5.2. Pseudopolicy: Accept Default and Reject the Rest

```yaml
# Intent specification ONLY; not vendor-specific router configuration.
policy_id: ISP-IN-DEFAULT-ONLY
direction: import
peer_role: isp
address_family: ipv4-unicast
rules:
  - sequence: 10
    match:
      prefix: 0.0.0.0/0
      prefix_length: exact
    action: accept
  - sequence: 100
    match: any
    action: reject
owner: network-routing-team
change_ticket: NET-2026-010
```

Live configs must verify **implicit deny, rule ordering, whether multi-condition matches act as AND or OR, and fallback behavior**. One vendor defaults to reject where another defaults to permit in certain stanzas—never assume.

### 5.3. Designing for Least Privilege

1. **Explicitly declare** route sources and purposes.
2. **Permit** only approved prefixes and lengths.
3. **Reject** out-of-scope routes by default.
4. **Log** rejected routes where supported without hurting control-plane performance.
5. **Test** nearly matching disallowed routes, especially more-specifics.
6. **Prune** ownerless rules, expired exceptions, and overly wide matches.

## 6. Importing from ISPs, Customers, and Partners Differs

**Neighbor role** dictates acceptable policies.

| Peer Role | Expected Routes | Defensive Controls |
| --- | --- | --- |
| **ISP → stub enterprise** | Default-only or contracted route subset | Pick right mode; cap prefix count and drop anomalies |
| **Customer → ISP** | Prefixes customer may originate | Prefix/ASN authority, IRR/RPKI where suitable, max-prefix |
| **Partner VPN → enterprise** | Integration subnets only | Contracted allowlists, VRFs, no default transit |
| **Internal iBGP** | Internal topology and route-reflection routes | Tenant/VRF/next-hop controls, curb unwanted spread |
| **Route server / peering fabric** | Public peering policy routes | Dedicated route-server policy; don't equate to direct ISP eBGP |
| **Cloud BGP VPN/Interconnect** | VPC/VNet or on-prem routes per propagation config | Control advertisements, overlaps, route-table associations |

**No single prefix-list fits every BGP relationship.** Stripping all **RFC 1918** private space on public Internet ingress makes sense, yet applying that filter to private VPN BGP breaks valid partner routes.

### 6.1. Maximum Prefixes

**Maximum-prefix limits** cap routes accepted per neighbor or family, catching route floods and protecting router memory/CPU.

Define:

- Baseline route counts and safe headroom.
- Breach action: **log, alert, tear down session, or warn-first** per product.
- Distinct caps for default-only, full table, and small-partner sessions.
- Auto-recovery timers and outage impact if sessions drop.
- Impact of legitimate aggregation/deaggregation.

Never set a tiny limit on a full Internet table and wonder why BGP drops, nor leave limits unbounded on a partner expected to send three subnets.

## 7. Export Policy and Route-Leak Prevention

A **route leak** happens when routes are advertised **beyond intended routing scope**, causing ASes or networks to pick paths violating commercial/technical relationships. An enterprise might accidentally relay routes learned from ISP A to ISP B, pulling traffic through a non-transit network.

### 7.1. Route-Leak Model

```mermaid
flowchart TD
    A["ISP A"]
    E["Enterprise / Partner AS\nnon-transit"]
    B["ISP B"]
    X["Destination / Internet"]
    A -->|"Route learned"| E
    E -->|"Out-of-policy leak"| B
    B -->|"Selects leaked path"| X
    E -. "Proper policy: reject re-export\nof ISP A routes to ISP B" .-> B
```

This diagram illustrates path relationships conceptually. Real leaks span multiple ASes, provider/customer/peer roles, and per-network tie-breakers.

### 7.2. Anti-Leak Principles at the Enterprise Edge

- Export only **organization-authorized prefixes** to Internet upstreams unless architected for transit.
- Never re-advertise **full tables**, defaults, private overlays, or other ISPs' routes without agreements.
- Enforce **outbound prefix allowlists** per eBGP peer.
- Verify post-filter exported routes rather than checking local RIB alone.
- Consider **BGP communities** and especially **BGP Roles/OTC (Only to Customer)** per standards/device support to curb inter-AS leaks—never treating them as universal magic across all peers.
- Maintain prefix ownership docs, contracts/authorizations, IRR/RPKI records, and change controls.

### 7.3. Risk of Overly Broad Redistribution

An unfiltered "redistribute connected/static/IGP into BGP" can dump **management subnets, loopbacks, private interconnects, or default routes** onto external peers.

Routing policy must filter right at the **redistribution point** and again at **neighbor export policies** as a second safety net.

## 8. Prefix Hijacks and More-Specific Hijacks

**BGP prefix hijacking** occurs when an AS announces routing info for a prefix without authorization, shifting routing—whether via misconfiguration or intent.

Two key forms to analyze:

- **Origin hijack:** an unauthorized AS announces a prefix claiming itself as origin.
- **More-specific announcement:** a subprefix is announced; via **longest-prefix match**, routers prefer the subprefix over the aggregate.

**Not every more-specific is malicious.** Enterprises legitimately deaggregate for traffic engineering within upstream limits, given authority and coordination.

### 8.1. Risk-Reduction Measures

| Measure | Helps With | Does Not Guarantee |
| --- | --- | --- |
| Neighbor prefix allowlists | Bounding peer received/exported prefixes | Accuracy if lists are wrong or too wide |
| RPKI ROV | Validating origin AS and prefix length against ROAs | Validating full AS_PATH or commercial roles |
| IRR-based filtering | Adding declared route/route6 and AS-set data | Freshness, completeness, or strong authentication |
| Max-prefix | Capping route-count explosions | Stopping a single-prefix hijack |
| BGP monitoring / route collectors | Alerting on origin, more-specific, and path shifts | Automatically blocking Internet-wide adoption |
| Export controls | Preventing self-inflicted bad exports | Stopping external organizations' misconfigurations |

RPKI and IRR are **supporting validation inputs**, never replacing prefix-ownership verification, carrier coordination, and live observation.

## 9. RPKI Route Origin Validation in Routing Policy

**Resource Public Key Infrastructure (RPKI)** supports publishing **Route Origin Authorizations (ROAs)**. A ROA states **which AS is authorized to originate** an IP prefix up to a maximum prefix length based on resource-certificate chains.

When BGP routers run **Route Origin Validation (ROV)**, route prefixes and origins are matched against ROA data.

### 9.1. Valid, Invalid, and NotFound

| ROV State | General Interpretation | Policy Handling |
| --- | --- | --- |
| **Valid** | Prefix and origin AS satisfy at least one covering ROA including maxLength | Eligible to proceed through remaining policies |
| **Invalid** | Covering ROA exists, yet route fails origin AS or prefix-length bounds | Strong candidate to **reject** per policy/scope |
| **NotFound** | No covering ROA exists to determine Valid/Invalid | **Does not mean malicious**; handle per policy and monitoring |

Evaluations follow formal ROV rules and real RPKI feeds. Never interpret **Valid = totally safe route** or **NotFound = bad route**.

### 9.2. Role of maxLength

Suppose **in a lab only** a ROA covers **203.0.113.0/24**, origin **AS64512**, maxLength **/24**. A **203.0.113.0/24** route from that origin scores Valid; a more-specific **203.0.113.0/25** violates maxLength under that ROA and scores Invalid.

**203.0.113.0/24 is documentation space and AS64512 is a private example ASN**: never announce them on the real Internet. Production ROAs must reflect legitimately allocated resources.

**Setting maxLength too wide** authorizes unintended subprefixes; setting it tighter than valid deaggregation causes **RPKI Invalid**. Synchronize ROA edits with route-advertisement plans.

### 9.3. RPKI Deployment Architecture

A standard layout:

```mermaid
flowchart LR
    Repos["RPKI repositories / ROAs"]
    Validator["RPKI validator cache\nverifies objects"]
    Router["Border router\nROV policy"]
    Peer["BGP neighbor"]
    RIB["Accepted / rejected routes"]
    Repos --> Validator
    Validator -->|"Validated prefix-origin data\nvia supported protocol"| Router
    Peer -->|"BGP UPDATE"| Router
    Router --> RIB
```

Routers pull verified prefix-origin payloads from **RPKI validators/caches** via supported protocols (such as RTR). Architect **reliability, TTLs, and redundancy** for caches/validators. Define exact behavior if validators drop or go stale rather than assuming routes auto-block or stay verified.

### 9.4. Critical Limits

- ROV checks only **origin AS** and prefix length, **never the full AS_PATH**.
- ROV-Valid routes can still traverse route leaks or unwanted paths.
- Many valid prefixes lack ROAs and evaluate **NotFound**.
- Faulty, stale, or broken ROAs can break reachability when Invalid is rejected.
- RPKI curbs certain origin hijacks yet never replaces neighbor import/export filtering or monitoring.

## 10. Common BGP Attributes in Policy

Routing policies do more than permit/reject; they **tune path preferences** within protocol and platform boundaries.

| Attribute | General Meaning | Security Note |
| --- | --- | --- |
| **LOCAL_PREF** | Higher values usually preferred intra-AS during BGP selection | Affects internal egress; never forces Internet inbound paths |
| **AS_PATH** | Sequence of ASes traversed; used for policy and loop prevention | Not cryptographic path proof; tie-breakers vary |
| **MED** | Inbound hint to neighboring AS; lower values usually preferred when compared | Providers may ignore; comparison rules vary |
| **COMMUNITY** | Policy tags grouping/triggering actions | Meaning depends on agreements, never source proof |
| **LARGE COMMUNITY** | Three 32-bit value tags aiding AS/policy separation | Map clearly and restrict who sets/reads them |
| **NEXT_HOP** | Next-hop router IP for the BGP route | Bad next hops block install or divert traffic |
| **WEIGHT / vendor-specific** | Local-only priority on certain network OSes | Non-standard, never propagated across ASes |

Attributes interact inside the **BGP best-path algorithm**. Never assume **shortest AS_PATH** alone wins; local preference, eligibility, origin, metrics, and tie-breakers follow the **exact product's sequence**.

### 10.1. Outbound Traffic Engineering

With two ISPs, preferring ISP A for most outbound flows uses inbound policy setting **higher LOCAL_PREF on ISP A routes**. Verify:

- Are next hops reachable?
- When ISP A fails, does ISP B truly take over?
- Must specific apps/targets use ISP B for permissions, contracts, or latency?
- Will asymmetric return paths break stateful firewalls or NAT?
- Should tuning apply per VRF/subnet rather than the entire AS?

### 10.2. Inbound Traffic Engineering

To nudge **how external networks enter yours**, use MED, AS_PATH prepending, or provider communities where supported—recognizing **no external AS is guaranteed to obey**.

For security requirements, prioritize **prefix-announcement controls and resilience**, never relying on path-hinting tricks to enforce access policies.

## 11. BGP Communities and Relationship Policies

**BGP communities** attach metadata tags enabling uniform classification or policy actions.

Examples include tagging:

- **Customer routes**.
- **Internal-only routes**.
- **Regional or service-group routes**.
- **Routes ISPs are asked to restrict** per agreement.

### 11.1. Why Communities Need Filtering

A community is just a tag in routing updates—**not proof of who is allowed to set it**. Accepting untrusted communities at ingress and honoring high-privilege actions lets neighbors trigger unintended shifts.

Principles:

1. Define **trusted community lists per peer role**.
2. **Strip/normalize** unauthorized tags at ingress where appropriate.
3. Set sensitive-action communities strictly in internal policies.
4. Document community meanings with carriers/partners.
5. Verify export policies never leak internal-only communities externally.
6. Never assume community values mean the same thing across devices/providers.

**NO_EXPORT** is a well-known community intended to curb external propagation per BGP rules, yet effectiveness still relies on neighbor compliance and design. For hard boundaries, keep **outbound prefix allowlists** rather than trusting one tag alone.

## 12. Security Policies for OSPF and IS-IS

BGP builds explicit per-neighbor import/export policies. **IGPs like OSPF/IS-IS** work differently: routers inside a domain/area share link-state data and compute paths via SPF.

### 12.1. Filtering Limits in IGPs

In **OSPF**, you cannot simply slap an inbound prefix-list on an interface and expect it to block **intra-area LSA flooding** like BGP import filtering. Routers in an area require a consistent link-state database. Restricting **inter-area routes at ABRs**, **external routes at ASBRs**, area types, and redistribution follows protocol-specific mechanisms.

In **IS-IS**, policies govern **L1/L2 boundaries**, redistribution, and prefix advertisements per product features; support varies across gear.

| Measure | Role |
| --- | --- |
| **Adjacency authentication** | Curbs unauthorized neighbors/updates when supported and configured properly |
| **Passive interfaces** | Blocks adjacencies on interfaces needing no routing protocol |
| **Scope where IGPs run** | Never enable OSPF/IS-IS on guest or untrusted access networks |
| **Area/level design** | Bounds topology visibility and complexity |
| **Redistribution filters** | Blocks restricted internal networks from leaking across domains |
| **Route tagging** | Marks route sources to prevent redistribution loops per policy |
| **Adjacency/LSDB monitoring** | Detects rogue neighbors, topology drift, and odd cost shifts |

### 12.2. Never Rely on Cost Tweaks to "Block" Paths

OSPF cost or IS-IS metric influences path preference **within the domain**, not security access. A high-cost route will still be used if primary paths fail. Protecting sensitive subnets demands **segmentation, firewalls/ACLs, and authorization**—never metric tweaks alone.

## 13. Route Redistribution: Prime Spot for Leaks and Loops

**Route redistribution** injects routes from one source into another protocol or routing domain, such as:

- Static → OSPF.
- OSPF → BGP.
- BGP → OSPF.
- Connected → BGP.
- Routes across VRFs or private domains where intentional leaking exists.

Redistribution carries high risk because broad rules accidentally spill **default routes, loopbacks, management VLANs, or partner routes** into unintended domains.

### 13.1. Control Principles

1. Inventory **prefixes to exchange**, owners, directions, and purposes.
2. Match tightly by **route source/type, prefix, tag, or community** where supported.
3. Use **route tags** to block feedback loops in bidirectional redistribution, knowing each protocol's tagging limits.
4. Avoid broad bidirectional redistribution without loop-prevention plans.
5. Prefer intentional summarization and controlled default routes over dumping every subnet.
6. Verify routes entering **RIB/FIB and outbound advertisements** in the right directions.
7. Retain **firewall controls** governing cross-boundary traffic.

### 13.2. Bad Intent vs Redesigned Policy

**Bad intent:** "Redistribute all OSPF routes into BGP toward the ISP so the ISP knows how to reach our enterprise."

This leaks **10.10.90.0/24 (management)**, **10.20.30.0/24 (IoT)**, **router loopbacks**, or default routes to external peers.

**Sound policy:** "Export only public prefixes the enterprise is authorized to originate; any OSPF/connected prefixes must pass per-peer allowlists and policies." For VPN partners, export only explicitly approved subnets, never the whole internal topology.

## 14. Default Routes, Summarization, and More-Specific Control

**Default routes** carry sweeping reachability. **Route summarization** groups subnets beneath a broader prefix. Both shrink tables yet risk obscuring unwanted paths or zones.

### 14.1. Default Routes

A branch router needing only hub connectivity may accept a default route. Yet injecting a default into restricted VLANs or VRFs creates **unintended traffic paths**.

Document:

- Who may **originate** default.
- Conditions for advertising (e.g., healthy upstream).
- Which VRFs/IGP areas/BGP peers may receive it.
- Failover/withdrawal triggers.
- Whether more-specific routes accidentally override blocked paths.

### 14.2. Summarization

Aggregating **10.20.0.0/16** hides numerous /24s, yet announcing a summary never proves **every subnet inside /16** is reachable or permitted.

Where **reserved, unused, blackhole, or management** blocks sit inside, define:

- Where the summary originates and whether real subnet paths exist.
- How traffic to nonexistent parts of the summary behaves.
- Whether external more-specifics can hijack traffic.
- Which networks remain firewall/NAC-protected regardless of summary announcements.

**Never sacrifice segmentation controls for smaller routing tables.**

## 15. Routing Policy Across VRFs, VPNs, and Segmented Networks

**VRFs (Virtual Routing and Forwarding)** isolate logical routing tables—such as **corporate**, **guest**, **management**, and **partner** VRFs—keeping reachability separated unless configured otherwise.

### 15.1. VRF Route Leaking

Shared services may span VRFs—for example, allowing guests to reach an enterprise-managed DNS resolver without touching management systems.

Instead of "leaking everything":

- Exchange only **needed service prefixes**.
- Bound direction, route scale, and next hops.
- Enforce **firewalls or service policies** at boundaries.
- Verify return paths and stateful inspection.
- Audit route-target/import-export policies in **MPLS VPN/EVPN** (syntax/semantics vary by vendor).
- Prevent **route feedback loops** among VRFs, statics, and BGP.

Leaking a route into a VRF grants reachability only—never access permission.

### 15.2. Site-to-Site VPN

An IPsec VPN with strong **encryption and tunnel auth** never verifies that **BGP route advertisements** inside the tunnel are authorized. Misconfigured partners can still send uncontracted prefixes.

Enforce **import/export filtering on in-tunnel BGP neighbors**, firewall subnet allowlists, tunnel/route monitoring, and failover verification.

## 16. Routing Policy in Cloud and Hybrid Networks

Clouds provide **VPC/VNet route tables, virtual routers, Transit Gateways, hub-and-spokes, VPN/Direct Connect/Interconnect**, and provider-specific propagation.

Never assume cloud routing works with on-prem syntax or blast radius. Many cloud route tables act as **static forwarding policies**, whereas hybrid BGP adds import/export and propagation.

| Scenario | Risk | Control |
| --- | --- | --- |
| On-prem advertises too broadly to cloud | Cloud learns paths to sensitive/unwanted ranges | BGP filters, route tables, segmentation |
| Cloud propagates default to all subnets | Workloads exit via unintended egress | Route-table associations and egress controls |
| VPC/VNet overlaps on-prem/partner CIDRs | Traffic misroutes or drops | IPAM, CIDR governance, controlled NAT/renumbering |
| VRF/VPC peering leaks routes out of scope | Widens blast radius across tenants/workloads | Route-table isolation, per-attachment policy |
| Direct link fails to backup VPN | Preference shifts cause asymmetry | Metrics/local-pref, health checks, failover drills |
| Cloud SG right yet route wrong | Traffic fails or detours around controls | Inspect FIB/route tables, SG/NACL, and flow logs |

**Cloud route tables never replace security groups/network ACLs and vice versa.** Routes determine paths; packet and identity controls govern authorization.

### 16.1. Switching Between Primary Private Link and Backup VPN

An enterprise pairs a primary private link with a backup cloud VPN, preferring the private link normally and failing over when health checks drop.

Verify:

1. Next hops and routes on **both on-prem and cloud** post-failover.
2. Firewall state/NAT when replies cross a different link.
3. Exact prefixes advertised across the backup.
4. Whether apps actually work even while BGP says up.
5. Cloud route quotas and convergence lag.
6. Whether logs/SIEM correlate **route changes + app latency** on one timeline.

Never cite "BGP established" alone as proof of end-to-end health.

## 17. IPv4 and IPv6 Require Separate Policies

Enterprises frequently harden IPv4 while leaving **IPv6 routes unfiltered**, especially when IPv6 rolls out later.

Key differences:

- **0.0.0.0/0** is IPv4 default; **::/0** is IPv6 default.
- IPv4 prefix-lists never protect the IPv6 address family.
- RPKI ROAs, origin validation, and filters must target the exact **AFI/SAFI**.
- Aggregation, global/public prefixes, ULA, link-local, and multicast differ in IPv6.
- In IPv6, **Neighbor Discovery/ICMPv6** is critical; never block ICMPv6 blindly with packet ACLs.
- MP-BGP carries multiple address families; IPv4 unicast policy protects neither IPv6 unicast nor VPNv4/v6 or EVPN.

Deployment checklists must verify **every enabled address family** and routes exchanged per neighbor.

## 18. Protecting Routing Control Planes and Neighbor Trust

Prefix filtering sits at the heart of routing policy, yet you must also harden **the channels forming and sustaining routing relationships**.

| Control | Purpose | Limitation |
| --- | --- | --- |
| **Neighbor authorization** | Form adjacencies/sessions only with approved peers | Requires accurate interface, source, ASN, and network configs |
| **BGP TCP authentication** | Curbs unauthorized connections/spoofing where supported | Depends on TCP MD5/TCP-AO, key lifecycle, interoperability |
| **GTSM / TTL security** | Rejects BGP packets arriving outside expected hop counts | Does not verify route contents inside the session |
| **OSPF/IS-IS authentication** | Protects routing exchanges per protocol/device support | Requires key management and adjacency scoping |
| **Control Plane Policing (CoPP)** | Shields router CPU from excessive control traffic | Bad thresholds drop valid BGP/OSPF/BFD packets |
| **Management access control** | Restricts SSH/API/SNMP/telemetry to admin zones | Still needs MFA/RBAC, logging, secret hygiene |
| **BFD** | Speeds forwarding failure detection where deployed | Does not verify routes; overly tight timers cause flaps |
| **RPKI/IRR filters** | Validates prefix announcement authority | Cannot replace neighbor/control-plane hardening |

**CoPP must permit essential routing protocols** such as BGP/IGP/BFD per design. Dropping TCP/179 or throttling control planes too tightly breaks adjacencies under normal load spikes.

## 19. Controlled Routing-Policy Change Design

Routing policies carry huge **blast radius**: one bad filter line can drop thousands of apps or leak routes worldwide. Sound workflows separate **intent**, **implementation**, and **verification evidence**.

### 19.1. Sample Policy Record

```yaml
# Design-scope pseudopolicy; not for direct router use.
policy_id: EDGE-EXPORT-OWN-PREFIXES
owner: network-security
peer_role: upstream-isp
peer_group: internet-transit
address_family: ipv4-unicast
direction: export
approved_origins:
  source: ipam-and-routing-registry
  verification: change-approved
controls:
  allow_only_approved_prefixes: true
  reject_unexpected_default_route: true
  reject_internal_private_routes: true
  reject_unapproved_more_specifics: true
  maximum_prefixes: based-on-reviewed-capacity
logging:
  track_policy_version: true
  monitor_advertised_prefixes: true
validation:
  expected_advertised_routes: approved-prefix-inventory
  negative_test: private-and-unapproved-prefixes-never-exported
rollback:
  artifact: previous-reviewed-config
  trigger: unexpected-advertisement-or-reachability-loss
```

This is an **intent model**, not a YANG schema, route-map command, or valid BGP config on any vendor. Public route tests must use **real organization-allocated prefixes**—never announce 192.0.2.0/24, 198.51.100.0/24, or 203.0.113.0/24 onto the Internet.

### 19.2. Pre- and Post-Change Steps

1. Define exact **neighbor, AFI/SAFI, VRF, import/export direction, prefix list, and attributes to modify**.
2. Capture baseline: session states, received/accepted/advertised routes, RIB/FIB, forwarding tests, service SLOs.
3. Reconcile new rules against prefix inventory, RPKI/IRR, contracts, and dependencies.
4. Run **positive/negative tests** in lab or policy-simulation tools, checking near-match and subprefixes.
5. Verify syntax and platform **route-refresh/soft-reconfiguration** mechanics to avoid dropping sessions unnecessarily.
6. Roll out per peer/small group within change windows under observation.
7. Compare post-change received/accepted/advertised routes, next hops, FIB, route counts, reachability, and app flows.
8. If deviations arise, **roll back** to the validated prior config, verify recovery, and log the timeline.

Avoid running **hard BGP resets** just to apply filters when platforms offer non-disruptive soft updates. Route-refresh and soft-clear behavior varies by vendor.

## 20. Collecting Evidence for Route Anomalies

### 20.1. Key Data Sources

| Source | Data to Inspect | Question |
| --- | --- | --- |
| **BGP neighbor/session** | Up/down, AFI/SAFI, ASN, accepted/received counts, notifications | Is the session healthy with expected route counts? |
| **Inbound policy logs/counters** | Permitted/denied prefixes, reasons, policy versions | Where was a route rejected? |
| **BGP route table** | Prefix, origin, AS_PATH, next hop, MED, LOCAL_PREF, communities, best | Which routes exist and won selection? |
| **RIB/FIB** | Installed route, next hop, interface, preference | Where will packets actually go? |
| **Outbound advertised routes** | Prefixes and attributes per neighbor | Any leaks or missing announcements? |
| **RPKI validator** | VRP age, ROAs, Valid/Invalid/NotFound, cache status | Is ROV data trustworthy and fresh? |
| **IGP LSDB/adjacencies** | Areas, neighbors, LSAs/LSPs, metrics, route types | Any topology or redistribution faults? |
| **Cloud route tables/flow logs** | Propagation, attachments, accepted/rejected traffic | How does cloud learn routes and move flows? |
| **Firewall/NGFW/VPN** | Sessions, policy hits, NAT, tunnels, HA state | Is traffic blocked downstream despite valid routes? |
| **Application telemetry** | Timeouts, latency, HTTP errors, SLOs | How are real users impacted? |

### 20.2. Illustrative Read-Only Commands

On FRRouting or similar CLIs, commands may include:

```text
show bgp summary
show bgp ipv4 unicast
show bgp ipv6 unicast
show bgp ipv4 unicast neighbors <PEER-IP> routes
show bgp ipv4 unicast neighbors <PEER-IP> advertised-routes
show ip route
show ipv6 route
```

These are **illustrative observation commands**, not guaranteed across every OS/version; some require Adj-RIB-In storage or elevated view rights. Never execute route/neighbor-modifying commands when strictly investigating.

On authorized Linux hosts, inspect routing tables non-destructively:

```bash
ip -4 route show
ip -6 route show
ip rule show

# Check which path the host picks to a documentation target
ip route get 192.0.2.10
```

`ip route get` reveals the host's current local decision, never proving every downstream firewall/VPN/cloud hop works. With VRFs or source/mark policy routing, test in matching context.

### 20.3. Distinguishing "No Route" from "No Permission"

- **No route:** FIB lacks a specific or valid default route, or next hop is unreachable.
- **Route rejected:** received from peer yet blocked by import filter.
- **Route not advertised:** blocked by export filter or failing origination rules.
- **Route present yet not best:** another protocol or attribute won selection.
- **Route in FIB yet traffic fails:** firewall, NAT, asymmetry, MTU, tunnel, endpoint, or app fault.

Do not edit firewalls just because apps time out when a BGP route vanished; nor widen BGP policies when routing is fine and the app returns **HTTP 403**.

## 21. Typical Investigation Scenarios

### 21.1. Case A — Partner Mistakenly Advertises Default Route

**Context:** enterprise expects only **10.40.20.0/24** over partner VPN, yet BGP logs show the partner sending **0.0.0.0/0**.

**Risk:** overly broad import policies can divert egress out the partner VPN instead of the ISP; never permit by default.

**Assessment:** inspect Adj-RIB-In/received routes (if visible), policy decisions, best path, FIB, and timestamps. Check static/IGP defaults to see if the new default actually installed.

**Control:** enforce inbound prefix allowlist permitting contracted routes only; reject default. Notify partner to fix export policy rather than masking the bug by bumping administrative distance.

**Acceptance:** valid partner route traverses VPN, partner default never installs/propagates, Internet users still exit the ISP.

### 21.2. Case B — RPKI Invalid After Prefix Change

**Context:** org shifts from announcing an aggregate to more-specifics for dual-homing; several upstreams drop the new announcements.

**Hypotheses:** ROA maxLength or origin AS forbids the new announcements (**RPKI Invalid**), or prefix-length filters/IRR lag behind.

**Investigation:** compare actual prefixes, origin AS, active ROAs, provider ROV status (if visible), advertised routes, and timelines. Check RPKI validator freshness rather than trusting one table alone.

**Fix:** align **ROA authorizations with valid announcement policies** and re-verify states; never simplify by **turning off ROV network-wide** over one bad ROA.

### 21.3. Case C — Redistribution Exposes Management Route to Partner

**Context:** engineer enables OSPF → BGP redistribution on a partner router; monitoring spots **10.10.90.0/24** in advertised routes.

**Risk:** partner learns paths to management subnets outside agreement. Firewalls may still block packets, yet **routing policy is broken**.

**Fix:** audit redistribution sources/filters and outbound policies. Block at both layers, keep rollback ready, confirm route withdrawal, and coordinate partner cleanup if needed.

**Acceptance:** only approved app prefixes advertised; management network absent from Adj-RIB-Out and monitors; firewalls continue blocking unauthorized traffic.

### 21.4. Case D — Cloud VPN Failover Causes Asymmetry

**Context:** private link drops, backup VPN BGP comes up, yet apps still time out.

**Symptoms:** on-prem routes via VPN while cloud still returns via private link, or stateful firewalls see only one leg.

**Investigation:** both-end RIB/FIBs, next hops, cloud propagation, tunnel status, security groups, NAT, and firewall sessions. Check return paths and trace a test transaction.

**Fix:** align failover/health policies and preferences in **both directions** so security enforcement follows data paths. Never use "BGP Established" as sole health proof.

### 21.5. Case E — OSPF Adjacency Up Yet New Subnet Unreachable

**Context:** new subnet fails to appear elsewhere after deploying a VLAN and redistribution.

**Possibilities:** subnet unadvertised, ABR/ASBR policy blocks it, broken summary, bad next hop, loop-prevention tag, or zone firewall deny.

**Investigation:** trace route source at origin router, inspect OSPF/IS-IS route types, border RIB/FIBs, and redistributed entries. Confirm **policies enforce at valid boundaries** rather than trying to filter intra-area LSAs via unsupported features.

## 22. Runbook for Route Leak/Hijack or Bad Policy Edit

### Step 1 — Identify Impact and Timing

- Which prefixes/ASNs/VRFs/AFI-SAFIs deviated?
- Which services and users are impacted?
- Did onset align with config edits, peer flaps, RPKI updates, or cloud failover?
- Could **traffic be crossing unapproved networks**?

### Step 2 — Gather Evidence Before Broad Edits

- Neighbor states, route counters, RIB/FIB, and advertised routes.
- Policy ID/version, commit diffs, approvers.
- RPKI origin validation, IRR, prefix ownership for public BGP.
- Flow/firewall/VPN logs and impacted app metrics.
- Route-collector/monitor feeds where accessible.

### Step 3 — Contain at the Exact Boundary

- Bad inbound routes from peer: tighten **inbound policy** to reject them.
- Bad outbound advertisements: fix **export policy** and verify route withdrawal.
- Bad redistribution: restore/tighten **redistribution filters**.
- External unauthorized origination: coordinate with upstreams/operators, RPKI/ROAs, and inter-org response channels.
- Bad RPKI ROAs: fix authorization records per process without leaving validation broken.
- Bad cloud routes: fix associations, propagation, and next hops in cloud control plane.

### Step 4 — Verify Recovery

- Unwanted routes gone from **accepted/installed/advertised** tables at target checkpoints?
- Legitimate routes stable and present?
- Both forward and return paths aligned?
- Firewalls/NGFWs/VPNs enforcing per design?
- Success rates, latency, and apps back within SLO?
- Did failover open unintended leaks or rogue defaults?

### Step 5 — Postmortem

Record timeline, root cause, evidence, policy activation time, convergence lag, blast radius, and preventive items. Update **prefix inventories, negative tests, owners/approvals, policy-as-code checks, and route alerts**.

**Avoid mass-clearing BGP neighbors/routes or resetting all sessions before locating the fault and blast radius**. Blanket resets can trigger far larger outages than the original bug.

## 23. Testing Routing Policy With Positive and Negative Tests

Strong suites prove not only that wanted routes work, but that **disallowed** routes never propagate.

| ID | Lab/Authorized Test Condition | Expected Outcome |
| --- | --- | --- |
| **T01** | ISP sends IPv4 default to stub enterprise | Import policy accepts exact 0.0.0.0/0 |
| **T02** | ISP sends out-of-contract prefix | Rejected per policy |
| **T03** | Partner sends 10.40.20.0/24 | Accepted into allowed VRF under conditions |
| **T04** | Partner sends default 0.0.0.0/0 | Rejected; egress unchanged |
| **T05** | Internal management subnet 10.10.90.0/24 | Never exported to partners/Internet |
| **T06** | Accepted route with unreachable next hop | Never treated as active forwarding path |
| **T07** | Out-of-allowlist more-specific prefix | Rejected even if covered by an aggregate |
| **T08** | Lab RPKI Invalid route | ROV policy enforces approved action |
| **T09** | Prefix lacking ROA (NotFound) | Handled per policy; never auto-tagged malicious |
| **T10** | IPv6 neighbor sends unexpected ::/0 | IPv6 import policy rejects |
| **T11** | Redistribute OSPF into BGP | Only authorized prefixes and tags export |
| **T12** | Lab primary ↔ backup failover | Bidirectional RIB/FIB switches cleanly; apps work |
| **T13** | Route selected yet firewall denies flow | Never relax routing policy to bypass ACLs |
| **T14** | Peer exceeds test route threshold | Alerts/throttles per tested design without sudden outage |
| **T15** | Untrusted peer sends privileged communities | Fails to gain unintended priority or exports |
| **T16** | Roll back deployed policy | Route counts, best/installed/advertised, and SLOs return to baseline |

Anomalous-route or leak tests must stay inside **labs/staging or authorized domains/neighbors**; never advertise documentation or unowned prefixes onto the live Internet.

## 24. Common Misconceptions

| Misconception | Consequence | Right Approach |
| --- | --- | --- |
| "Having a route means having access." | Routes grant reachability, never user auth | Pair with firewalls, segmentation, and AuthZ |
| "Accepted routes can be re-advertised." | Route leaks, unintended transit | Maintain separate import and export policies |
| "0.0.0.0/0 le 32 means default only." | Matches all IPv4 prefixes | Use exact prefix-length and test |
| "Raising metric blocks a path." | Route still chosen if alternates vanish | Reject route in policy; use ACLs to block packets |
| "BGP up means service healthy." | Route missing from FIB, bad next hop, or broken return | Verify RIB/FIB and end-to-end flows |
| "RPKI Valid stops all hijacks." | Valid origin never proves entire AS_PATH | Pair with filtering, monitoring, ownership data |
| "RPKI NotFound means malicious." | Many valid prefixes lack ROAs | Handle via risk-based policy |
| "Just drop Invalid without managing ROAs." | Faulty ROAs cause self-inflicted outages | Sync RPKI ops with route announcements |
| "BGP communities prevent all leaks." | Tags rely on peer compliance and execution | Enforce outbound allowlists and test |
| "Filter OSPF intra-area like BGP." | Fails to curb LSA flooding as expected | Enforce at ABR/ASBR/redistribution boundaries |
| "Redistribute connected all is harmless." | Leaks management, private links, unwanted subnets | Filter explicitly before and after redistribution |
| "IPv4 filters protect IPv6." | IPv6 routes leak unobserved | Separate policies per AFI/SAFI |
| "Cloud route tables act as firewalls." | Packets still need SG/NACL/ACL/identity rules | Govern both routing and security controls |
| "Two ISPs guarantee working failover." | Return paths, NAT, or health checks can fail | Drill end-to-end failover chains |
| "Clear BGP all safely applies filters." | Causes widespread reachability drops | Use change plans and route-refresh/soft-reconfig |
| "Ping tests suffice." | ICMP is filtered and misses app state | Check RIB/FIB, sessions, DNS/TLS/app telemetry |

## 25. Routing Policy Design and Operations Checklist

- [ ] Maintain inventories of ASNs, neighbors, VRFs, AFI/SAFIs, prefixes, and owners.
- [ ] Every ISP/customer/partner/iBGP/cloud link has explicit roles and trust boundaries.
- [ ] Inbound policies permit authorized routes only with exact prefix-length bounds.
- [ ] Outbound policies advertise owned/authorized prefixes only; no internal/default leaks.
- [ ] More-specifics explicitly controlled rather than trusting aggregate checks alone.
- [ ] Separate policies for default-only, full table, private partners, and transit if authorized.
- [ ] Max-prefix and prefix-count alerts tuned to real baselines and hardware capacity.
- [ ] RPKI ROV architected with monitored validators and clear Invalid/NotFound rules.
- [ ] ROA origin/maxLength stays synchronized with BGP export changes.
- [ ] Never treat RPKI, IRR, or BGP communities as full AS_PATH proof.
- [ ] Standardized use of LOCAL_PREF, MED, AS_PATH, and next hops with failover tests.
- [ ] Communities stripped/normalized at untrusted edges; meanings documented.
- [ ] OSPF/IS-IS enforce adjacency auth, passive interfaces, and proper area/level design.
- [ ] Redistribution applies prefix/tag filters, loop prevention, and leak checks.
- [ ] No VRF/route-target/private-subnet leaks outside approved scope.
- [ ] Cloud/hybrid VPNs and route propagation audited for both forward and return legs.
- [ ] IPv6 and all active address families carry dedicated policies/filters.
- [ ] Control planes, management planes, and neighbor sessions properly hardened.
- [ ] Baselines track received/accepted/best/installed/advertised routes and policy versions.
- [ ] Flows, firewalls, VPNs, SIEM, and app telemetry correlate on synchronized timestamps.
- [ ] Negative tests verify disallowed routes—especially defaults/more-specifics/mgmt—stay blocked.
- [ ] Policy edits undergo review, simulated diffs, maintenance windows, and rollback planning.
- [ ] Avoid hard-resetting neighbors unless needed and impact-assessed.
- [ ] Runbooks exist for route leaks/hijacks, RPKI Invalids, bad next hops, and cloud failover.
- [ ] Temporary exceptions audited with clear owners and expiry dates.
- [ ] All testing stays strictly within authorized networks, prefixes, and ASNs.

## 26. Conclusion

**Routing policy** governs **reachability information and route selection/advertisement decisions**, not application permissions or individual packet filtering. Routing security requires **independent import and export policies**, **prefix allowlists + length constraints**, tight redistribution/VRF controls, neighbor hardening, and monitoring across received, selected, FIB-installed, and advertised routes.

In BGP, **route leaks, prefix hijacks, origin validation, and traffic engineering** must align with peer roles and technical limits. **RPKI ROV** curbs origin spoofing yet never certifies the entire AS_PATH; **communities, LOCAL_PREF, and MED** shape paths without replacing prefix or firewall controls. Across IGPs, cloud, and hybrid networks, always map exactly where routes are learned, filtered, and propagated.

Secure network architecture unites **routing policy + segmentation + firewalls/NGFWs + VPNs + DNS + IDS/IPS/NDR + cloud IAM and observability**. Policy quality is judged not solely by counting "valid" routes, but by **rejecting unauthorized routes, preserving valid connectivity during failover, and explaining every change with verifiable data**.
