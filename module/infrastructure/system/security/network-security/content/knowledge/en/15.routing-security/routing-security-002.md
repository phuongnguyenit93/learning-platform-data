# Route Advertisement

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Routing security  
> **Topic:** **Route advertisement** — how routers announce reachability to prefixes, how that information is accepted and propagated, and defenses against mis-advertisement, *route hijacks*, *route leaks*, and operational errors. This lesson connects routing security with segmentation, firewalls, VPNs, cloud, IDS/IPS, and network resilience.

## Learning Objectives

After this lesson, learners can:

1. Explain route advertisement, prefix, next hop, route origination, route propagation, route redistribution, and the relationship between control plane and forwarding/data plane.
2. Distinguish route advertisement in **BGP** from IGPs such as **OSPF** or **IS-IS**, as well as static and default routes.
3. Design **import/export** policies, prefix filtering, prefix-length controls, route-maps/policies, neighbor authentication, max-prefix limits, and route-change monitoring.
4. Distinguish **route hijacks**, **route leaks**, misconfigurations, blackholing, and path anomalies; understand the limits of each source of evidence.
5. Explain **RPKI ROA/Route Origin Validation (ROV)**, the three states Valid/Invalid/NotFound, and why RPKI origin validation does not validate the entire AS path.
6. Verify route-advertisement consistency across the Internet edge, internal networks, cloud/hybrid, VPNs, VRFs, and EVPN.
7. Establish deployment, rollback, and response procedures with authorized tests that do not alter live Internet routing.

## 1. What Is Route Advertisement?

**Route advertisement** is the act of a router or routing control component **announcing reachability to one or more destination networks** to neighbors/peers according to the active protocol and policy. Announced data typically consists of a **network prefix** (e.g., `10.20.0.0/16`), accompanied by information helping peers select paths such as next hop, preference attributes, and AS path.

For example, in a lab, router A knows network `10.20.10.0/24` resides behind it. If A advertises that prefix to router B and B **accepts** the information, B can choose A as the path toward the prefix. However:

- **Advertised** does not mean the peer **received** it.
- Peer **received** does not mean the route was selected as **best**.
- Route **selected** does not mean it was **successfully installed in the forwarding table**.
- Having a route and working forwarding **does not mean firewalls/ACLs/IAM permit application access**.
- Connectivity toward the destination network **does not guarantee a valid return route** exists.

Therefore, when stating an advertisement is "active," you must distinguish **sending, receiving, accepting, path selection, installation, and actual forwarding**.

### Key Terms

| Term | Practical Meaning | Security Point to Remember |
|---|---|---|
| **Prefix / NLRI** | Destination network range, such as IPv4/IPv6 CIDR | Must control ownership, scope, and prefix length |
| **Route origin** | Where reachability information originates per protocol interpretation | Does not automatically prove an organization is authorized to announce the prefix |
| **Next hop** | Address or interface used to forward along the chosen path | Must be reachable and must not point down an unintended path |
| **Neighbor / peer** | Router establishing a routing exchange relationship | Allow only trusted peers with proper roles and policies |
| **RIB** | Routing Information Base; the routing process/router's route database | Holds candidate and selected routes per platform |
| **FIB** | Forwarding Information Base; data used to forward packets | May differ from RIB temporarily or due to resource limits |
| **Import policy** | Conditions to accept/modify routes received from a peer | Reject out-of-scope prefixes/attributes |
| **Export policy** | Conditions to announce routes to a peer | Do not advertise unauthorized routes |
| **Route redistribution** | Injecting information from one protocol/table into another | Easily leaks internal routes or creates loops accidentally |
| **Route leak** | Routes propagated beyond intended scope/routing relationships | Can cause diversion, outages, or internal path exposure |
| **Route hijack** | A prefix is announced/accepted from an unauthorized source | Can pull traffic onto an unintended path |

**Prefix length:** `/24` is more specific than `/16` in IPv4, so a `10.20.10.0/24` route (if valid and usable) can govern traffic to that subnet over `10.20.0.0/16` via **longest-prefix match** during forwarding. This is why **more-specific prefix** advertisements require dedicated controls.

## 2. From Advertisement to Real Traffic: Control Plane and Data Plane

```mermaid
flowchart LR
    O["Router A: network 10.20.10.0/24"]
    B["Router B: receives route"]
    P["Import policy + validation"]
    R["RIB / best path"]
    F["FIB / forwarding"]
    S["Security zone / Firewall"]
    D["Destination 10.20.10.15"]
    O -->|"Route advertisement / BGP or IGP"| B
    B --> P
    P -->|"Route accepted"| R
    R -->|"Install next hop"| F
    F -->|"Data traffic"| S
    S -->|"If policy allows"| D
    P -. "Deny or reject" .-> X["Route not used"]
```

In this model:

1. Router A sends reachability information.
2. Router B evaluates the route against **protocol rules, route policies, and enabled verification mechanisms**.
3. Router B may learn multiple paths to the same prefix and pick one per its algorithm/config.
4. The selected route can be programmed into the FIB if the next hop and resources permit.
5. Actual data packets must pass ACLs, firewalls, security zones, tunnels, and application policies before reaching the service.

**Crucial separation:** BGP/OSPF/IS-IS primarily manage **path information**, not user permissions to invoke APIs or query databases. A route leak can create an unintended network path; actual impact also depends on firewalls, identity, application authorization, and return paths.

### Three Layers to Observe Simultaneously

| Layer | Question | Tools/Evidence |
|---|---|---|
| **Control plane** | Which routes are received, exported, filtered, selected? | Neighbor state, Adj-RIB-In/Out or equivalent tables, policy hits, RIB |
| **Data plane** | Where do actual packets go and where are they dropped? | FIB, lab traceroute, interface counters, packet/flow logs |
| **Security/application** | Are connections and actions authorized? | Firewalls, VPN/NAC, IAM, API/DB audits, IDS/IPS |

Full investigations also require **time synchronization** across routers, firewalls, collectors, and applications. When routes flap rapidly, logs without consistent timestamps easily lead to false conclusions.

## 3. Route Advertisement in BGP

**Border Gateway Protocol (BGP)** exchanges reachability information, commonly between **Autonomous Systems (ASes)** on the Internet using eBGP and within an AS via iBGP or suitable alternative designs. BGP is also used in certain private networks, VPNs, and overlays such as EVPN.

A BGP update carries route info consisting of NLRI and context-appropriate path attributes. Attributes relevant to security and path control include:

| Component | Common Role | Configuration Risk |
|---|---|---|
| **NLRI / prefix** | Announced destination network | Exporting unauthorized, overly specific, or private/bogon ranges to the Internet |
| **AS_PATH** | Sequence of ASes traversed per BGP | Forged or anomalous paths; does not self-authenticate origin or every hop |
| **NEXT_HOP** | Advertised next-hop address | Unreachable next hop, broken route recursion, wrong VRF |
| **LOCAL_PREF** | Intra-AS path preference; higher values generally preferred in BGP selection | Mis-assigned preference can pull traffic onto unwanted paths |
| **MED** | Inbound hint between ASes under specific comparison conditions | Not universally honored across all peers/providers |
| **Communities** | Policy tags passed between routers/ASes | Mis-tagged communities can alter export/preference/blackhole behavior |
| **ORIGIN attribute** | Origin type in the BGP algorithm | **Not** proof of prefix ownership or RPKI origin AS validation |
| **MP_REACH_NLRI / MP_UNREACH_NLRI** | Extensions for reachability in address families like IPv6/VPN/EVPN | Policies missing an address family can miss routes |

Attributes and best-path tie-breaking depend on standards, active attributes, and product implementation. **Do not apply one rigid tie-breaker list to every vendor**; read and test the actual algorithm during incident analysis.

### eBGP and iBGP

- **eBGP** exchanges routes across different ASes; business-relationship and trust boundaries are especially critical.
- **iBGP** distributes BGP info within an AS; requires proper route-reflector or full-mesh design, next-hop reachability, route policy, and loop prevention.
- **Route reflectors** reduce iBGP session counts but widen the blast radius of misconfigured export/import policies, requiring monitoring of reflected routes.

**An established BGP session does not prove routes are valid.** A properly identified peer can still send out-of-agreement routes due to misconfiguration or an incident, so filters **must exist on every session/relationship**.

## 4. How Does Advertisement in OSPF and IS-IS Differ from BGP?

Inside internal networks, **Interior Gateway Protocols (IGPs)** also propagate reachability, but using a link-state model different from BGP.

| Property | BGP | OSPF | IS-IS |
|---|---|---|---|
| Typical environment | Inter-AS, large networks, VPN/EVPN, datacenters | Within an organization/admin domain | Within an organization/admin domain, especially large networks |
| How info propagates | UPDATE carrying route/path attributes | LSAs flooded within an area/appropriate scope | LSPs flooded within a level/appropriate scope |
| Path decision | BGP policy and best-path selection | SPF from link-state database and metrics | SPF from link-state database and metrics |
| Security boundary | Peer role, import/export, RPKI/ROV, prefix filter | Neighbor/interface, area, LSA/redistribution, auth | Neighbor/interface, level, LSP/redistribution, auth |
| Common risks | Route leak, origin hijack, more-specific route, bad export | Forged/bad LSAs, flooding, default/redistribution errors | Forged/bad LSPs, flooding, metric/redistribution errors |

**Standard terminology:** OSPF advertises **Link-State Advertisements (LSAs)**; IS-IS advertises **Link-State PDUs (LSPs)**. Avoid describing all three protocols as if they all send "BGP route updates."

In OSPF, a router does not simply receive a prefix and pick a path independently like BGP; it builds a **link-state database** and runs SPF to compute routes. Controlling LSA sources, adjacencies, areas, and redistribution therefore matters more than mimicking eBGP policies on every link.

### Static and Default Routes

**Static routes** are configured directly and not advertised automatically. However, they **can be injected into BGP/OSPF/IS-IS** if operators configure corresponding origination/redistribution.

A **default route (0.0.0.0/0 or ::/0)** has very broad impact: if exported erroneously, traffic lacking a more-specific route can traverse unintended systems. Default-route origination needs explicit conditions—for example, advertising only when the **upstream path is truly operational** and intended policy holds. Tracking and failover mechanisms must be lab-tested.

## 5. Import Policy and Export Policy — The Most Critical Defense Boundary

In BGP and many routing systems, **import/inbound policy** processes routes from a neighbor before accepting them into processing tables; **export/outbound policy** determines which routes are announced to a neighbor.

```mermaid
flowchart LR
    P["Peer receives/sends routes"]
    I["Inbound/import filter"]
    R["Local RIB and best-path"]
    E["Outbound/export filter"]
    O["Neighbor receives route"]
    P --> I
    I -->|"Only approved prefixes/attributes"| R
    R --> E
    E -->|"Only routes within granted scope"| O
    I -. "Reject + audit" .-> X["Route not installed"]
    E -. "Deny export + audit" .-> Y["Not advertised"]
```

**Default principle:** at routing relationship boundaries, if information is missing or unapproved, design for **deny/unadvertised by default** within policy scope where the platform supports it. Never assume "because a peer is established, accept or export everything."

### Policy Matrix by Peer Type

| Relationship | Accept from Peer | Export to Peer | What to Avoid |
|---|---|---|---|
| **Upstream/provider** | Contracted routes (full table or default/partial), with validation | Own AS prefixes and customer prefixes authorized for transit per policy | Exporting routes learned from one provider to another provider unless business/transit is authorized |
| **Customer** | Only prefixes the customer is authorized to originate/transit | Service routes per agreement, often full table/default | Customer advertising others' prefixes or flooding excessive prefixes |
| **Lateral peer** | Peer's routes and approved customer cone | Own AS prefixes and authorized customer prefixes | Exporting routes learned from providers or other peers causing a leak |
| **iBGP route reflector** | Routes per cluster/client and internal policy | Routes permitted to be reflected within AS scope | Accepting wrong next hops or routes crossing tenant/VRF bounds |
| **Private network partner** | Only agreed service prefixes | Only prefixes serving the partner | Learning default/Internet or unnecessary management networks |

This is a **common evaluation model**; transit contracts, route servers, peering specifics, and internal architectures may require different policies. Always rely on **actual agreements and the source of truth**.

### Vendor-Neutral Policy Example

```yaml
policyId: BGP-EXPORT-EDGE-001
environment: lab
peerRole: external-provider
neighbor: "AS65020"
sourceAS: "AS65010"
export:
  allowedPrefixes:
    - "198.51.100.0/24"
    - "2001:db8:100::/48"
  deny:
    - "unapproved-prefix"
    - "private-network-to-public-internet"
    - "route-learned-from-other-provider-unless-transit-approved"
  requireChangeApproval: true
import:
  permittedMode: default-route-only
  prefixes:
    - "0.0.0.0/0"
    - "::/0"
  validateNextHop: true
logging:
  neighborChanges: true
  policyCounters: true
  routeChanges: true
owner: network-operations
```

**Warning:** this is a **simulated policy description**, not ready-to-paste router syntax. AS65010/AS65020 belong to private AS ranges for lab use; `198.51.100.0/24` and `2001:db8::/32` are documentation ranges. **Do not advertise these illustrative prefixes/ASes to the public Internet**. In real networks, replace them with owned/authorized ASNs, prefixes, import/export rules, and verified router parameters.

## 6. Prefix Filtering and Prefix Length

A **prefix filter** defines which network addresses and **prefix lengths** are accepted or announced. It remains a foundational safeguard even when RPKI is deployed.

### Why Both Address and Mask Length Must Be Checked

Suppose in a lab AS65010 owns `10.20.0.0/16` and is authorized to distribute only `10.20.10.0/24` and `10.20.20.0/24` internally. Using a policy that "allows any prefix inside /16" without length bounds could accidentally admit many unapproved very specific routes. Explicitly permitting only the two /24s is far easier to bound.

For public BGP, filters can evaluate:

1. Prefixes genuinely owned for origination or belonging to authorized customers;
2. **Prefix length** matching route policy, upstream filters, and Internet propagation norms;
3. **Special-use, private, link-local, loopback, multicast, and documentation** ranges not meant for public announcement;
4. Separate policies for IPv4 and IPv6;
5. Overlapping or unexpected more-specific routes.

There is **no single global prefix-length threshold** guaranteed to be accepted by every network. Common length-filtering norms exist on the Internet, but each carrier and address family has specific rules; confirm with peers/providers during design.

### Prefix Filters Do Not Replace Route Origin Validation

An allowlisted prefix can **still be advertised by the wrong AS** if policy does not validate origin. RPKI ROA/ROV partially addresses whether an **ASN is authorized to originate a prefix** on the Internet. Conversely, an RPKI Valid route can still be rejected by import/export policies if it falls outside the current relationship or business need.

## 7. Origination, Aggregation, and Redistribution

### Route Origination

A router can advertise a prefix when that route is present and satisfies the protocol/platform's origination conditions. For instance, a BGP `network` statement on many platforms requires an **exact matching route** in the RIB; exact syntax and conditions vary by router.

**Never advertise a prefix merely because it appears in a planning list**: ensure real forwarding capability, failover plans, and no traffic blackholing.

### Aggregation / Summarization

An **aggregate route** (e.g., /16 instead of multiple /24s) shrinks routing tables and can simplify policies. However, overly broad summarization when parts of the underlying network are unreachable can pull traffic toward a point with no path to the destination.

**Safe design:** advertise a summary only when capable of handling traffic for that scope, knowing required more-specifics and downstream failure behavior; install intentional discard/Null routes only after understanding the consequences, never as a substitute for reachability.

### Cross-Protocol Redistribution

When injecting static/OSPF/IS-IS/connected routes into BGP or vice versa:

- Specify valid route sources; never use uncontrolled "redistribute everything."
- Apply tags/communities/route sources or equivalents to prevent **redistribution loops**.
- Control metrics, administrative distance/preference, and next hops.
- Verify no management, link-local, guest, or internal subnets leak to the Internet.
- Design independent policies for IPv4/IPv6 and each VRF.
- Plan for route withdrawal when the source route disappears.

A common source of failure is **unfiltered bidirectional redistribution**, which feeds routes back into the original protocol in a new form, causing loops or path shifts.

## 8. Route Hijack: False Origin or More-Specific Advertisement

In BGP contexts, a **route hijack** typically means an AS announcing a prefix it is unauthorized to originate, or a **more-specific** pulling traffic away from a legitimate prefix. Impact depends on intermediate AS policies, prefix lengths, and the real network; it can cause diversion, disruption, or traffic misdelivery.

### Conceptual Example

Organization A intends to announce prefix P. Another network emerges advertising P or a subprefix of P via an unauthorized BGP path. Some networks accept the route and select paths per BGP/prefix matching, causing traffic bound for A to be diverted or fail.

**Not every unexpected route is malicious.** Bad advertisements can result from misconfiguration, overly broad import/export rules, migrations, mis-aggregation, or peering procedures lacking checks. Threat modeling should describe **risk/impact**; attributing intent requires separate evidence.

### Mitigations

- Publish accurate RPKI ROAs for public prefixes and authorized origin ASNs;
- Deploy ROV at route-receiving edges where appropriate;
- Filter prefixes and peer relationships, capping permitted more-specifics;
- Monitor BGP origin changes, AS_PATH changes, more-specifics, and reachability from multiple vantage points;
- Coordinate rapidly with upstreams/peers when invalid announcements are identified;
- Govern source routes and prefix-origin changes during migrations.

## 9. Route Leak: Propagating Routes Beyond Permitted Relationships

A **route leak** is the announcement of a route beyond the routing scope or relationship it is permitted to traverse. A classic example is an AS learning routes from provider A and **exporting them to provider B or peer C** despite not being authorized to provide transit between them. This can cause path detours, overload, outages, or traffic flowing through networks with different capacity or trust levels.

```mermaid
flowchart TD
    A["Provider A"]
    B["Customer AS / intermediate network"]
    C["Provider B"]
    D["Internet destination"]
    A -->|"Valid BGP routes"| B
    B -->|"Export policy error: route leak"| C
    C -->|"Path altered / traffic attracted"| D
    E["Export policy: no uncontracted transit"] -. "Must block at B" .-> B
```

### How Does a Hijack Differ from a Leak?

| Perspective | Route Hijack | Route Leak |
|---|---|---|
| Core issue | Announcing reachability for a prefix from an unauthorized origin or unauthorized more-specific | Forwarding routes across unauthorized relationships |
| Can it have a valid origin ASN? | Often characterized by invalid origin; other cases involve complex path techniques | **Yes**; origin remains valid, but distribution path is wrong |
| Does RPKI ROV reliably block it? | Blocks some origin-invalid cases when policy rejects them | **Not** sufficient to detect/block all route leaks |
| Primary controls | ROA/ROV, prefix filters, origin monitoring | Role-based import/export, AS-path/relationship checks, policies, leak detection |
| Consequences | Lost/altered reachability, diversion, blackhole | Unintended transit, path skew, congestion, traffic exposure |

**BGP Roles and OTC (Only-to-Customer)** are standardized to help curb certain route leaks when both peers and devices support and configure them properly. They **supplement**, rather than replace, prefix export/import policies and relationship checks. Production deployments should consult RFC 9234 and product capabilities.

## 10. RPKI, ROA, and Route Origin Validation

**Resource Public Key Infrastructure (RPKI)** provides certification infrastructure for Internet number resource holdings and route-origin authorization. A **Route Origin Authorization (ROA)** binds an **IP prefix, maximum prefix length, and authorized origin ASN**. Routers or verification systems use RPKI data to apply **Route Origin Validation (ROV)** to public BGP routes.

### Conceptual Verification Chain

```mermaid
flowchart LR
    OWN["IP resource holder / LIR"]
    ROA["ROA: Prefix + MaxLength + Origin AS"]
    RP["RPKI relying-party validator"]
    RTR["Router receives validated prefix-origin data"]
    B["BGP route from peer"]
    D{"Origin validation"}
    V["Valid"]
    I["Invalid"]
    N["NotFound"]
    OWN --> ROA
    ROA --> RP
    RP -->|"e.g., RTR protocol"| RTR
    B --> D
    RTR --> D
    D --> V
    D --> I
    D --> N
```

### The Three Important States

| ROV State | Simple Meaning | Handling Considerations |
|---|---|---|
| **Valid** | Matching ROA validates the advertised origin ASN and prefix length | Can proceed through remaining import policies; **does not** guarantee a clean path |
| **Invalid** | Covering ROA exists, but origin ASN or advertised length violates authorization | Commonly configured to reject/deprefer under tested policy and operational guidance |
| **NotFound** | Insufficient covering ROA data to determine Valid/Invalid | **Does not** mean Invalid or malicious; evaluate via other import policies |

**Key point:** RPKI ROAs verify **origin authorization**; they do not prove every AS_PATH hop is genuine, do not prove a neighbor is permitted to **export** the route per relationship, and do not authenticate application/TLS payloads.

### Lab Illustration of a ROA

Suppose documentation network `198.51.100.0/24` has a fictional ROA `origin AS65010, maxLength /24`. A BGP route for exact `198.51.100.0/24` with origin AS65010 **matches** this fictional dataset. If subprefix `198.51.100.0/25` is advertised, it **exceeds maxLength /24**, making it invalid under this ROA. Any origin other than AS65010 also fails the check.

**ROV logic simulation only:** `198.51.100.0/24` is a documentation prefix and AS65010 is a private AS; they **cannot be used as a real public ROA**. In production systems, ROAs are managed by the resource holder or authorized entity via the corresponding RPKI portal.

### RPKI Operational Risks

- Wrong ASN in a ROA during upstream swaps/origin migrations;
- Overly wide `maxLength` enabling more valid subprefixes than intended;
- Forgetting ROAs for legitimate more-specifics or anycast origins;
- Outdated validator/cache, dropped RTR sessions, or stale data;
- Router policies misinterpreting NotFound/Invalid;
- Deploying ROV on only part of the edge while other paths ingest unchecked routes.

Design **validator unavailable/stale data** behavior according to product capabilities and policy: never assume all routes turn Valid when verification disconnects, nor silently drop the whole Internet without understanding fail-safe/fail-operational behavior. Monitor freshness, sessions, and fallback policies.

## 11. Complementary Sources: IRR, Prefix Lists, and Route-Leak Prevention

The **Internet Routing Registry (IRR)** holds objects describing policies, prefixes, and relationships across routing databases; it can seed filter generation after checking trustworthiness. However, **IRR data can be stale, inconsistent, lack cryptographic guarantees**, or differ in scope.

Therefore:

- Never treat any single IRR object as absolute truth;
- Check source, owner, last-updated time, and registry policies;
- Combine **RPKI ROA/ROV** with prefix filters and peer contracts;
- Automate prefix-list generation from trusted sources with review/diffs, size limits, and rollback;
- Monitor ROA/IRR/AS-SET changes and the risk of generating overly broad filters;
- Maintain role-based export/import policies against leaks.

Some deployments use **ASPA (Autonomous System Provider Authorization)** or other path/relationship validation mechanisms to help detect route leaks, depending on standardization and support status at deployment time. Do not state that "ASPA completely replaces RPKI origin validation" or assume universal router availability.

### RPKI Valid Routes Can Still Be Leaked

Consider a route for customer X's prefix with a valid ROA. An intermediate network can still announce that route in violation of transit/peering rules. The origin ASN in AS_PATH remains valid, so the route can test **Valid** under ROV even though its **export path is wrong**. That is why role-based export control is an independent defense layer.

## 12. Protecting Routing Sessions and the Control Plane

Route advertisement paths can be disrupted if neighbor sessions, control devices, or transport protocols are attacked or misconfigured.

### Common Protection Layers

| Measure | Effect | Limitations / Notes |
|---|---|---|
| **Peer allowlist / control-plane ACL** | Only approved addresses/neighbors can reach control ports | IP ACLs do not cryptographically authenticate the true peer |
| **BGP TCP MD5 / TCP-AO when supported** | Mitigates certain session spoofing/tampering risks per protocol | Does not verify prefix ownership or route correctness |
| **GTSM / TTL security** | Curbs certain spoofed BGP packets from afar in suitable topologies | Does not protect all multi-hop/tunnel designs |
| **OSPF/IS-IS authentication** | Prevents neighbors lacking matching keys from joining per mechanism | Requires key management/rotation and adjacency testing |
| **Control-plane policing (CoPP)** | Rate-limits excessive traffic hitting router CPU/control plane | Bad thresholds can drop legitimate hellos/updates |
| **Management plane isolation** | Restricts SSH/API/NETCONF and config changes | Still requires MFA/RBAC/PAM, auditing, and device hardening |
| **BGP prefix filters + max-prefix** | Limits bad routes and abnormal route counts | Cannot absolutely classify every route leak or hijack |
| **RPKI ROV** | Verifies authorized origin ASN for public prefixes | Does not validate full AS path or export semantics |
| **BGP Roles/OTC** | Aids detection/prevention of certain relationship leaks when properly set | Requires mutual support and accompanying policies |
| **Change management / immutable backups** | Reduces misconfigurations and aids recovery | Does not independently inspect live routing tables |

Traditional BGP uses TCP port 179 for sessions, yet filtering that port alone is insufficient. OSPF runs on IP protocol 89; IS-IS runs directly over the data-link layer with distinct characteristics. **Never apply the same TCP port ACL across all IGPs.**

**Key-change caution:** rotating keys or enabling authentication on only one side can bring neighbors down. Plan coordinated cutovers, verify platform support, and prepare rollback.

## 13. Route Advertisement in VRF, VPN, EVPN, and Datacenters

In modern infrastructure, route advertisement goes well beyond the Internet.

### 13.1 VRF and Internal Route Leaking

**Virtual Routing and Forwarding (VRF)** creates logically separate routing tables. One VRF can share identical prefixes with another, yet paths are not exchanged without explicit configuration.

When **route leaking between VRFs** supports shared services, management, or specific production flows:

- specify exactly which prefixes may be imported/exported and why;
- avoid pulling all guest/dev/test routes into production/management;
- apply route targets or policies suited to the platform;
- ensure intended firewall/IPS paths still apply;
- verify the **return direction**;
- audit who changes VRF tables and import/export rules.

Here, **"route leak"** can refer to **reachability leakage across internal routing domains**, distinct from inter-AS Internet route leaks yet sharing the same principle: **paths exceeding permitted scope**.

### 13.2 BGP EVPN/VXLAN

EVPN uses BGP to advertise overlay reachability, potentially including MAC/IP and other route info depending on EVPN route type, design, and vendor. EVPN route-target import/export policies dictate which VTEPs/tenants learn that reachability.

Risks when policy is misconfigured:

- a tenant/VRF learns out-of-scope routes;
- overlay routes are advertised with wrong next hops or VTEPs;
- route targets are mis-shared, breaking isolation;
- route types/address families are improperly filtered;
- control plane holds routes while the underlay is unreachable, blackholing traffic.

**Do not substitute public Internet RPKI ROAs for EVPN tenant authorization.** Underlay protection, peering, EVPN route policies, VRF/RTs, and cloud/application authorization must work together.

### 13.3 SD-WAN, VPN, and Hybrid Cloud

Route advertisement across BGP over VPN, private interconnects, SD-WAN, or cloud transit directly determines which workloads can reach other security zones. For example:

| Scenario | Potential Error | Control to Verify |
|---|---|---|
| On-prem → cloud VPC/VNet | Advertising the entire management range into a partner VPN | Per-environment prefix filters/route tables/import-export |
| Cloud transit/hub-spoke | Guest spoke receives unneeded production routes | Segmentation route policies and firewall PEPs |
| VPN user/branch | Wrong default route sends traffic down an unintended path | Split/full tunnel design, route precedence, DNS |
| Multi-region disaster recovery | Advertising DR routes before services are ready | Health/conditional origination and failback plan |
| Partner BGP peering | Accepting overly broad prefixes or wrong address families | Prefix contracts, max-prefix, auth, monitoring |
| EVPN tenant | Importing the wrong route target | RT policy, tenant isolation, route visibility |

Cloud route tables may not run BGP directly on every subnet; intermediate services learn BGP routes and program route tables. Distinguish **routes advertised by peers** from **routes accepted and actually programmed by the cloud control plane**.

## 14. Route Advertisement and Other Security Layers

Wrong route advertisements can open paths to sensitive networks or divert traffic elsewhere, though ultimate impact depends on downstream controls.

| Layer | Route-Security Question |
|---|---|
| **Segmentation** | Are there routes between disallowed zones? Are intended firewalls bypassed? |
| **Firewall/ACL** | Do rules still match properly when next hops/interfaces/zones shift? |
| **VPN/ZTNA** | Which tunnels advertise which prefixes? Network entry does not equal app authorization |
| **NAC/Wi-Fi** | Could guests or BYOD learn routes to internal subnets due to misconfiguration? |
| **IDS/IPS/NDR** | Do sensors remain in the real data path after routes change? |
| **DNS security** | Does DNS return the right IP while the network lacks a route, or does routing send traffic to the wrong place? |
| **WAF** | Does the origin gain a path bypassing the WAF after routing/peering changes? |
| **DDoS protection** | Do route changes bypass scrubbing/CDN/Anycast or overload the wrong link? |
| **Cloud IAM / application authz** | Does expanded reachability coincide with unauthorized access rights? |
| **Observability** | Are logs/flows sufficient across both control-plane updates and data-plane traffic? |

For example, a backend should query the DB only through an inspection firewall. If new cloud peering and route advertisements create a **direct path** between two subnets, the central firewall may lose visibility over that traffic. Every routing change must therefore be reviewed **not only on routers, but also across security-zone diagrams and policy enforcement points**.

## 15. Monitoring Route Advertisements and Anomaly Detection

### 15.1 Key Signals

| Metric/Event | Possible Meaning | Suggested Triage |
|---|---|---|
| **BGP neighbor up/down** | Session loss, path change, connectivity impact | Check timestamps, auth/transport errors, maintenance |
| **Received/accepted/advertised prefix count** | Route volume shift | Distinguish received counts from policy-accepted and exported counts |
| **Max-prefix warning/shutdown** | Peer exceeded quota or table grew unexpectedly | Check legitimate growth, filters, route source, and recovery plan |
| **Unexpected origin AS** | Prefix observed with origin differing from baseline/ROA | Check RPKI, migrations, external route collectors |
| **New more-specific prefix** | Narrower route affecting forwarding | Confirm owner, traffic-engineering need, hijack event |
| **AS_PATH/next-hop change** | Path and peer shifted | Compare versions/maintenance, route selection |
| **RPKI Invalid spike** | Routes violating ROA or ROA misconfigured | Inspect ROA data, origin, maxLength, validator health |
| **Route flap/withdrawal** | Unstable connectivity | Check interfaces, convergence, policies, upstream |
| **VRF/EVPN RT import change** | Tenant/zone learning different routes | Check isolation and overlay/underlay |
| **Unexpected default route** | Large-scale traffic path shift possible | Verify source, import policy, reachability |
| **Traffic path asymmetry** | Forward and return follow different paths | Stateful firewalls, NAT, authorized traceroute, FIB |
| **Sensor path changes** | Traffic no longer traverses intended IDS/IPS | Flow logs, routing policies, sensor coverage |

A **route flap** can stem from maintenance, failing interfaces, upstream shifts, route withdrawals/re-originations, or benign causes. Never assume every routing anomaly is a hijack.

### 15.2 RIB/FIB/Adj-RIB and Telemetry

- **Adj-RIB-In / received routes** (when exposed by product): routes from peers before and/or after certain policy steps per platform semantics.
- **Loc-RIB / selected routes:** routes chosen by BGP for routing purposes.
- **Adj-RIB-Out / advertised routes:** routes actually advertised to a peer, potentially shaped by update-groups/route-policies.
- **RIB and FIB:** routes in the routing table versus routes used to forward packets.

**Caution:** display names like `received-routes`, `routes`, `advertised-routes`, or soft-reconfiguration vary by product and config. Never infer a router actually sent a prefix solely because it resides in the local RIB.

### 15.3 Logs and Supporting Sources

- Router/route-reflector BGP state, update logs, and BMP (BGP Monitoring Protocol) where supported;
- independent Internet route collectors/vantage points to see propagated paths;
- RPKI validator status, RTR session health, ROA data, and prefix change schedules;
- IRR/source-of-truth inventory, IPAM, CRM/peering contracts;
- NetFlow/sFlow/IPFIX or flow logs to observe data traffic;
- firewalls/IDS/IPS, cloud route logs, VPNs, and applications to verify real impact.

**Protect telemetry:** routing tables, session details, and topologies can be sensitive; restrict access and avoid publishing full internal details openly.

## 16. A Threat Model for Route Advertisement

Use STRIDE to identify weaknesses along the advertisement pipeline:

| STRIDE Category | Scenario | Defenses |
|---|---|---|
| **Spoofing** | Spoofing a peer/control-plane identity or route origin | Peer auth, ACL/GTSM, RPKI ROV, policies |
| **Tampering** | Unauthorized or erroneous edits to route policy/ROA/neighbor/RT | RBAC/PAM, IaC review, change control, auditing |
| **Repudiation** | Unknown actor changed export filters or created ROAs | Change logs, versioning, approvals, route-update evidence |
| **Information Disclosure** | Leaking internal prefixes over peering or revealing topology via leaks | Export deny, VRF isolation, restricted telemetry |
| **Denial of Service** | Bad announcements/more-specifics/withdrawals causing blackholes or router CPU overload | Prefix filters, max-prefix, CoPP, route stability |
| **Elevation of Privilege** | Route bypasses a security boundary creating reachability later exploited via weak authz | Coordinated routing policy, firewall/segmentation, IAM |

### Sample Threat Statement

> An edge router connects to a provider and a peer without relationship-based export policies. If routes learned from the provider are advertised to the peer, the network can become uncontracted transit, causing path diversion, link congestion, or control-point bypass. Mitigate via export allowlists, BGP roles/OTC if supported, route-leak alerts, change reviews, and testing advertised routes prior to production rollout.

**Distinguish impact from evidence:** a route appearing at a peer proves reachability was announced/received; concluding data was stolen or users were exposed requires matching **network flow and application evidence**.

## 17. Designing Layered Defenses for the Internet Edge

A secure Internet edge can include these controls:

```mermaid
flowchart TD
    SRC["IPAM + owner/authorization + route policy source"]
    POLICY["Prefix/AS-path/relationship filters"]
    ROA["RPKI ROAs for owned public prefixes"]
    VAL["RPKI validator + RTR health"]
    NEI["BGP peers: provider/customer/peer"]
    IMP["Import policy + ROV"]
    RIB["RIB/FIB"]
    EXP["Export policy + allowed origin/customer routes"]
    MON["BMP/router events + route collectors + SIEM"]
    FW["Firewall / segmentation / DDoS scrubbing"]

    SRC --> POLICY
    SRC --> ROA
    ROA --> VAL
    NEI --> IMP
    VAL --> IMP
    POLICY --> IMP
    IMP --> RIB
    RIB --> EXP
    POLICY --> EXP
    EXP --> NEI
    RIB --> FW
    NEI -. "BGP state, route changes" .-> MON
    RIB -. "RIB/FIB diff" .-> MON
    EXP -. "Advertised routes" .-> MON
    VAL -. "ROA/validator state" .-> MON
```

**Design points:**

1. Use a **source of truth** to track authorized prefixes and neighbor relationships.
2. Build reviewed **import/export allowlists**; never auto-update filters from unverified data.
3. Manage **ROAs** with exact origins and `maxLength`, checking ahead of origin/anycast changes.
4. Enable **ROV** under tested policies and monitor validators/RTR.
5. Curb route leaks with role-based policies; BGP Roles/OTC support where deployable.
6. Bound received route counts (max-prefix) and monitor session health.
7. Harden the control plane, router management, and configuration backups.
8. Observe route changes from **outside your AS**, not solely on internal routers.
9. Ensure rerouted traffic still passes through appropriate security controls.

Never treat "turning on RPKI" or "setting max-prefix" as a silver bullet. Each has distinct coverage gaps and operational risks.

## 18. Deployment and Change Workflow for Route Advertisement

### Step 1 — Inventory

Catalog prefixes, origin ASes, peer ASNs, neighbor addresses, IPv4/IPv6 addresses, interfaces, VRFs, RPKI ROAs, IRR records, and dependent applications. Identify owners, upstream contacts, maintenance windows, and priority services.

### Step 2 — Define Desired State

For each peer relationship, record:

- Which prefixes are **accepted** and why;
- which prefixes are **exported** and under what origin/customer authorization;
- anomalous AS paths/roles to reject;
- permitted more-specifics and max-prefix thresholds;
- ROV actions for Valid/Invalid/NotFound;
- route-maps/communities/local-pref/NEXT_HOP if used;
- the role of default routes and failover plan;
- separate protections for IPv4/IPv6/EVPN/VPN address families.

### Step 3 — Generate and Review Policy

Policies should be generated/reviewed from the source of truth with code review/tickets and syntax checks. A single change can affect multiple neighbors if using shared route-maps or prefix-sets; **assess blast radius** before applying.

### Step 4 — Non-Production Testing

Use a simulator/lab/route-policy test suite to confirm:

- Legitimate own/customer prefixes are exported;
- unauthorized prefixes are rejected;
- route leaks from provider to peer cannot occur;
- default routes and more-specifics follow design limits;
- RPKI origin-invalid routes follow approved policy;
- RPKI NotFound is not misclassified as Invalid;
- route withdrawals or neighbor loss do not create unexpected blackholes;
- routes program cleanly into the FIB and firewalls stay on the data path.

### Step 5 — Canary Rollout and Verification

Once approved, roll out to a narrow scope first, comparing **received/accepted/advertised route diffs** and external route monitors from suitable vantage points. Check before/after traffic, latency/packet loss, peer sessions, RPKI cache, DDoS protection, and partner reachability.

### Step 6 — Rollback and Post-Change Review

Archive before/after configs, changed policies, and owner. Keep an approved restoration procedure ready, avoiding blanket resets of all peerings without assessing impact. Post-change, watch route flaps, reachability, default routes, traffic paths, and reports from upstreams/customers.

### Illustrative Change-Control Manifest

```yaml
changeId: "CHG-ROUTE-DEMO-002"
scope: "Lab eBGP AS65010 to AS65020"
addressFamilies:
  - ipv4-unicast
  - ipv6-unicast
expectedExports:
  ipv4: ["198.51.100.0/24"]
  ipv6: ["2001:db8:100::/48"]
expectedImports:
  mode: default-only
rejectConditions:
  - origin-not-authorized
  - prefix-outside-inventory
  - unexpected-more-specific
  - relationship-route-leak
  - special-use-prefix-to-public-peer
observability:
  - bgp_neighbor_state
  - advertised_prefix_diff
  - accepted_prefix_diff
  - rpki_validator_health
  - traffic_reachability
rollback: "Restore the reviewed last-known-good route policy"
owner: "network-team"
approvalRequired: true
```

Addresses and ASes in this manifest are strictly **lab data**. Never treat an illustrative policy as real router commands, and never announce documentation prefixes to the Internet.

## 19. Practice: Safe Testing of Route Advertisement

Simulate three virtual routers in an isolated lab (no live Internet peering):

- `R-A / AS65010`: edge router of the test network.
- `R-B / AS65020`: simulated provider.
- `R-C / AS65030`: simulated lateral peer.

Documentation ranges used: `198.51.100.0/24` and `2001:db8:100::/48`. **Lab use only**—never send BGP updates to real peers or the Internet.

### Defensive Requirements

1. R-A exports only **approved** prefixes to providers/peers.
2. Never export routes learned from provider R-B to peer R-C without a transit agreement.
3. R-A accepts only the default route from the provider per the lab scenario.
4. Simulate ROA and ROV data inside a **logical test harness**; do not create documentation ROAs in live Internet RPKI.
5. If a route arrives with an origin mismatching simulated authorization data, validation returns Invalid and follows lab policy.
6. If a BGP neighbor drops, verify route withdrawal/failover and simulated service availability.

### Test Matrix

| Case | Lab Input | Expectation |
|---|---|---|
| **Valid export** | R-A has `198.51.100.0/24` in inventory | Exported only if origination/export policies match |
| **Wrong-source export** | R-A learns an unapproved prefix from R-B | Must not advertise that prefix to R-C |
| **Invalid more-specific** | Exporting `198.51.100.0/25` when only /24 allowed | Rejected by prefix-length policy |
| **Default import** | R-B advertises valid `0.0.0.0/0` | R-A accepts per import policy |
| **Out-of-list import** | R-B advertises a non-default prefix | R-A rejects under default-only scenario |
| **Origin validation Invalid** | Lab ROA covers prefix with a different ASN | Rejected/depreferred per test policy, record kept |
| **Origin validation NotFound** | No relevant ROA data | Not mislabeled Invalid; still evaluated by other policies |
| **Lost next hop** | R-B session/underlay fails | R-A stops blackholing traffic via stale out-of-policy route |
| **IPv6 policy** | IPv6 route outside allowlist | Rejected accordingly, do not test IPv4 alone |
| **VRF isolation** | Guest route exported toward management VRF | Not imported without explicit authorization |

### Gherkin Tests

```gherkin
Feature: Route advertisements respect network trust boundaries

  Scenario: Only approved local prefixes are exported
    Given a lab router owns a documented approved prefix
    And the prefix has a matching reachable origination route
    When its eBGP export policy evaluates the route
    Then the approved route may be advertised to the intended peer
    And unapproved more-specific routes are not advertised

  Scenario: Provider-learned routes are not leaked to a peer
    Given a lab router learned a route from an upstream provider
    And no transit agreement authorizes exporting it to a lateral peer
    When the export policy evaluates that route
    Then it denies the route advertisement to the peer
    And a policy decision is available for audit

  Scenario: RPKI invalid origin follows a documented rejection policy
    Given lab validation data authorizes prefix P for origin AS65010
    And a route for P has a different origin ASN
    When origin validation runs
    Then the route is classified Invalid
    And the configured lab policy rejects or deprioritizes it as specified
    And the raw route and validation result remain observable

  Scenario: RPKI NotFound is not confused with Invalid
    Given no relevant validated authorization data covers prefix P
    When origin validation runs
    Then the state is NotFound
    And a separate import policy decides whether the route is accepted

  Scenario: A default route does not bypass management segmentation
    Given a default route is learned from an authorized lab provider
    When a normal application workload attempts a management connection
    Then firewall and authorization controls still enforce their policy
    And no administrative action is granted solely from reachability

  Scenario: A rollback restores previously verified reachability
    Given a reviewed route policy and a recorded last-known-good version
    When a changed lab export filter causes an unexpected route withdrawal
    Then the operator can restore the previous policy
    And route visibility and service reachability are revalidated
```

**Practice scope:** all scenarios use simulators, policy tests, or virtual routers within authorized systems. You never need to send bogus advertisements to public peers to validate security principles; altering production routing can cause widespread outages.

## 20. Choosing Observations and Diagnostics for Route Anomalies

A routing incident usually requires **layered analysis**:

```text
1. Neighbor/session:
   - session established/down? authentication/hold timer?
2. Import:
   - what NLRI/attributes did the peer send?
   - did filter/ROV accept or reject?
3. Best path:
   - is the route in RIB? why did another route win?
4. FIB/next hop:
   - is next hop reachable? is route programmed in data plane?
5. Export:
   - is the prefix actually advertised to the right peer?
6. Security:
   - do firewall/VRF/VPN/ACL permit the flow?
7. End to end:
   - do bidirectional connectivity and applications succeed?
8. Change/audit:
   - who changed what, where, policy version, and timestamp?
```

### Symptom Table

| Symptom | Possible Cause | Priority Checks |
|---|---|---|
| BGP peer Established but no routes learned | Import filter, wrong AFI/SAFI, peer not exporting, ROV, route withdrawn | Received/accepted, policy hits, negotiated AF |
| Router has route but destination unreachable | Unreachable next hop, FIB, return route, firewall, MTU | RIB/FIB, next-hop recursion, ACLs, return path |
| Advertisement missing post-deploy | Origination condition, bad prefix-list, deny/allow order | Local route presence, export policy, advertised route diff |
| Too many routes advertised | Overly broad redistribution, fail-open filter, route leak | Prefix count, AS_PATH, policy diff, owner |
| Max-prefix tears down peering | Quota too low or peer sending abnormal route volume | Logs, route count, agreement, and recovery plan |
| Internet route suddenly changes origin AS | Legitimate ROA/migration or hijack | RPKI, external route collectors, upstream confirmation |
| RPKI Invalid spike | Bad ROA, missing maxLength, origin change, cache update | ROA object, origin path, RTR/validator health |
| IPv4 works, IPv6 loses route | Missing IPv6 AFI/SAFI export/import, differing policy | BGP IPv6 table, v6 next hop, v6 ACLs |
| Cloud VPN has route but app unreachable | Route table, tunnel, security group/NACL, IAM | Cloud route installation, security policy, app authz |
| Traffic skips IDS/IPS after change | Next hop, peering/VRF/route symmetry changed | FIB, flow/sensor placement, routing policy |
| Heavy route flapping | Interface, hold timer, path instability, upstream issue | Session counters, link errors, timeline, maintenance |
| Valid route flagged as a leak | Wrong relationship model or transit exception | Peer contract, source of truth, role mapping |

**Do not conclude solely from a one-way traceroute.** Stateful firewalls, tunnels, ECMP, NAT, and return paths complicate visibility; rely on logs from actual devices and check the return direction.

## 21. Playbook for Suspected Route Hijack/Leak

### 21.1 Verify the Situation

- Record prefix, origin ASN, observed AS_PATH, next hop, timestamp, and sensor/vantage point.
- Check whether the route appears at **multiple collectors** or just one router/peer.
- Determine if an approved migration, anycast shift, ROA update, traffic engineering, or maintenance is underway.
- Compare internal RIB/FIB/advertised routes against externally observed routes.
- Assess actual impact: lost reachability, latency/packet loss, traffic diversion, firewall bypass, SLA impact.

### 21.2 Determine Scope and Priority

- Which organization/customer prefixes are affected?
- Which AS and peer are propagating the route?
- Are IPv6, VPN, private routes, or anycast affected?
- Is there any sign of account/admin compromise altering routers or ROAs?
- Which services are down or showing signs of traversing a new path?

Distinguish **severity of a route anomaly** from **severity of an incident** based on real impact. An origin shift can be normal during a migration, while a brief route leak can still be severe if it touches critical systems.

### 21.3 Authorized Impact Mitigation

Following approved procedures:

- If your own network mis-exported routes, restore the **export filter** or perform a controlled withdrawal of the bad advertisement.
- If the bad route comes from an upstream/partner, supply evidence and coordinate with their network operations.
- If a ROA is truly misconfigured, correct it from the authoritative portal, accounting for cache/ROV propagation delays.
- Inspect and guard firewalls/segmentation, as traffic may shift paths during remediation.
- Never arbitrarily reset multiple BGP peers or announce new more-specifics onto the Internet just to "test" without assessing risk.
- Increase external monitoring, ensure high-availability service paths, and notify business owners.

### 21.4 Post-Incident Review

- Preserve route update/withdraw timelines, policy versions, ROA/IRR changes, provider tickets/contacts, and traffic evidence.
- Verify routes returned to the intended origin/AS path/relationship and edge FIBs.
- Check WAF, DDoS scrubbing, IDS/IPS, cloud routing, and VPNs for remaining bypasses.
- Add regression tests for the specific filter/role/ROA mistake that caused the issue.
- Re-audit peer exception expirations, data sources, and configuration backups.

## 22. Common Misconceptions

**"BGP peer established means it's safe to accept all routes."** False. A valid peer can still send bad routes via misconfiguration or abuse; import/export policies and source controls are essential.

**"RPKI Valid proves every hop in AS_PATH is trustworthy."** False. ROV primarily verifies prefix origin authorization; path validation and export relationships are separate problems.

**"RPKI NotFound means the route is malicious."** False. NotFound only indicates insufficient matching authorization data to mark Valid or Invalid; handle according to policy.

**"RPKI Invalid is always an attack."** No. It can result from wrong origin/maxLength in a ROA or unsynchronized network changes. It remains a signal to filter/investigate per policy.

**"A route seen on the router means the router is advertising it."** No. You must inspect selected routes and exported/advertised routes for each peer and address family.

**"If a route exists, the application is definitely reachable."** No. Firewalls, return routes, VPNs, DNS, IAM, and service state still govern outcomes.

**"Prefix aggregation is always good because it reduces route count."** No. Overly broad summaries can pull traffic into paths lacking real reachability or break isolation.

**"Only blocking private routes at the Internet edge is enough."** No. You need prefix/AS-path/relationship filters, ROV, IPv6 coverage, max-prefix, session protection, and change review.

**"Route leaks and hijacks are the same thing."** No. Route leaks may keep a legitimate origin while exporting across wrong relationships; hijacks usually involve unauthorized prefix/origin announcements or more-specifics.

**"Advertising more-specifics is always an attack."** No. It can serve legitimate traffic engineering/failover, provided there is clear ownership, matching ROA maxLength, and provider policy alignment.

**"One perimeter firewall stays secure even if routes change."** No. New paths can bypass PEPs; always compare topology, FIB, and flows after changes.

**"Monitoring internal routers alone suffices to detect Internet hijacks."** No. Appropriate external vantage points/route collectors are required because external announcements might never enter your internal tables.

## 23. Self-Check Questions

1. **How does route advertisement differ from forwarding?**  
   Advertisement is control-plane reachability signaling; forwarding is data-plane packet handling via the FIB. Firewall/app policies remain independent.

2. **Why inspect advertised routes rather than only the local RIB?**  
   A route in the RIB may be blocked by export filters, not selected as best, lack a valid next hop, or belong to another address family.

3. **What does an RPKI ROA contain?**  
   An authorization binding a prefix, maximum prefix length, and origin ASN through the Internet resource certification system.

4. **How do Invalid and NotFound differ?**  
   Invalid conflicts with covering ROA data; NotFound lacks sufficient data to determine validity. Never lump the two together.

5. **Can a BGP route leak occur even when a prefix is RPKI Valid?**  
   Yes. A route with a valid origin can still be exported to an unauthorized peer relative to routing relationships.

6. **Why is max-prefix both helpful and potentially disruptive?**  
   It detects/caps abnormal received prefix counts; a bad threshold or shutdown mode can tear down legitimate peering.

7. **Do OSPF/IS-IS send BGP UPDATE messages?**  
   No. OSPF uses LSAs and IS-IS uses LSPs; neighbor, authentication, and route-propagation mechanics differ from BGP.

8. **Why must routes and firewalls be checked together when adding cloud peering?**  
   Cloud peering can create new paths bypassing intended PEPs, breaking network-reachability isolation between security zones.

9. **When investigating a blackhole, what should you inspect beyond the BGP session?**  
   RIB, next hop, FIB, return routes, firewall/ACL/NAT, host/application state, and upstream health.

10. **Why are 198.51.100.0/24 and 2001:db8::/32 for lab use only?**  
    They are reserved for documentation/examples; they are not public routes an organization is authorized to advertise on the Internet.

## 24. Route Advertisement Security Checklist

- [ ] Maintain clear inventories of prefixes/ASNs/neighbors/VRFs/AFI-SAFIs, owners, and authorization sources.
- [ ] Enforce import/export policies by peer role, contract, and granted scope; never default to Any/Any accept or export.
- [ ] Prefix filters inspect both **prefix and length**, IPv4/IPv6, special-use/private ranges, and more-specifics.
- [ ] Controls prevent provider/peer-learned routes from leaking across wrong relationships.
- [ ] Origination/aggregation/redistribution have conditions, tags, and loop/blackhole testing.
- [ ] Public prefixes have accurate ROAs and checks for origin ASN/maxLength during migrations.
- [ ] ROV handles Valid/Invalid/NotFound properly, monitoring validator/RTR health and stale data.
- [ ] IRR and filter-generation sources are verified, versioned, and reviewed.
- [ ] BGP Role/OTC or other leak-prevention mechanisms are evaluated per product capabilities.
- [ ] Neighbors are scoped by address/role; authentication and GTSM/TTL security enabled where appropriate.
- [ ] Control-plane policing and management ACLs do not drop legitimate routing traffic.
- [ ] Max-prefix is tuned to expected route counts with alert thresholds and rollback plans.
- [ ] Verified RIB, FIB, Adj-RIB-In/Out, next-hop reachability, and return paths.
- [ ] VRF/VPN/EVPN route-target import/export never crosses tenant or security-zone boundaries improperly.
- [ ] Cloud/hybrid routes and firewalls/IDS/IPS/DDoS scrubbing remain along intended data paths.
- [ ] External route monitoring, origin-AS alarms, route-flap, unexpected more-specific, and default-route alerts are active.
- [ ] Tested via route simulator/lab without announcing documentation prefixes in Internet peering.
- [ ] Every change carries an owner, ticket, version, peer impact assessment, pre/post diff, and rollback.
- [ ] Playbooks cover upstream contact, ROA/policy verification, evidence preservation, and post-incident recovery.
- [ ] RIB/route/peer logs and topologies are access-controlled, time-synchronized, and protected against tampering.

## Conclusion

**Route advertisement** is a core pillar of routing security: it determines **which networks are announced, who learns them, and what paths can form from that information**. A bad route can destroy reachability, create uncontracted transit, cause blackholes, or open bypasses around security controls even when applications are untouched. Resilient defense combines **import/export policies, prefix filtering, route-origin controls, RPKI/ROV, neighbor and control-plane protection, route-volume limits, multi-point monitoring, and change control**.

When architecting secure networks, evaluate routing alongside **firewalls/segmentation, VPNs, IDS/IPS, DNS, WAF, DDoS protection, and cloud IAM**. Control-plane signals reveal **which routes were announced/accepted**, while data-plane and application evidence determine the **true impact** on services, access control, and data.

**Further reading:** RFC 4271 (*BGP-4*); RFC 6811 (*BGP Prefix Origin Validation*); RFC 6482 (*A Profile for Route Origin Authorizations*); RFC 9234 (*Route Leak Prevention and Detection Using Roles in UPDATE and OPEN Messages*); RFC 7454 (*BGP Operations and Security*); RFC 5925 (*TCP Authentication Option*); RFC 5082 (*Generalized TTL Security Mechanism*); RFC 7432 (*BGP MPLS-Based Ethernet VPN*) and RFC 8365 (*A Network Virtualization Overlay Solution Using EVPN*) for overlay address families; RFC 2328 (*OSPF Version 2*) and RFC 5340 (*OSPF for IPv6*). During implementation, always verify route-policy behavior, RPKI validator behavior, peer-role support, VRF/EVPN semantics, and exact CLI syntax for your platform.
