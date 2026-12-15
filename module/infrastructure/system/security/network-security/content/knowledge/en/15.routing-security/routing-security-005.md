# Route Leak

> **Chapter:** Routing security  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Focus:** Understanding and preventing BGP routing leaks outside authorized scope; distinguishing them from route hijacks and intentional inter-VRF route sharing; designing import/export policies, inspecting control-plane and data-plane evidence, inter-AS monitoring, incident response, and building layered network defenses.

## 1. What Is a Route Leak?

A **route leak** in **inter-Autonomous System (AS) BGP** occurs when an AS **advertises routing information beyond its authorized or intended distribution scope**, causing other networks to select paths inconsistent with connectivity relationships and routing policies. RFC 7908 defines and classifies these issues in inter-domain routing.

Example: an enterprise connects to **two Internet service providers**. The enterprise learns many prefixes from Provider A for its own outbound traffic, yet an export-policy error causes it to re-advertise routes learned from A to Provider B. B may view routes advertised by the enterprise as coming from a **customer**, select paths through the enterprise, and forward traffic for prefixes the enterprise does not serve at all. The enterprise suddenly becomes an **unintended transit point**, severely distorting traffic paths.

**Not every unexpected BGP announcement is a route leak.** A prefix originated by an unauthorized AS may be a **route origin hijack**; subnets mixed across VRFs may be **internal route leaking**; two networks sharing overlapping CIDRs create **routing ambiguity**. These are related but distinct issues requiring different verification steps.

Route leaks can stem from **misconfiguration**, untested changes, confused customer/provider/peer roles, router OS bugs, or malicious intent. Never assume every route leak is a deliberate attack.

### Learning Objectives

After this lesson, learners can:

1. Explain **AS, eBGP, AS_PATH, prefix, import/export policy, customer/provider/peer**, and **valley-free** paths.
2. Distinguish **route leaks, route hijacks, route injections**, **VRF route leaking** errors, and data-plane faults.
3. Explain why **RPKI Route Origin Validation (ROV)** is necessary yet **does not automatically stop all route leaks**.
4. Build route distribution matrices per BGP relationship under **default deny / explicit export**.
5. Understand how **BGP Roles and Only-To-Customer (OTC)** aid leak prevention per RFC 9234, along with deployment limits.
6. Design monitoring across routers, route collectors, flow telemetry, applications, and carrier feeds.
7. Execute runbooks for containment, rollback, propagation checks, and controlled recovery verification.

## 2. Inter-Domain Routing Foundations: AS, BGP, and Prefixes

The Internet consists of **Autonomous Systems (ASes)** run by organizations under individual routing policies. BGP exchanges **IP prefix** reachability and path attributes among routers/ASes. Enterprises may also run **iBGP** internally, whereas **inter-domain route leaks** primarily arise at **eBGP** boundaries between ASes.

| Concept | Meaning | Route-Leak Relevance |
|---|---|---|
| **AS/ASN** | Organization or routing-policy domain identified by an AS number | Defines announcing/receiving relationships and operational accountability |
| **NLRI/prefix** | Advertised destination network, e.g., 203.0.113.0/24 | Subject that may be exported out of scope |
| **eBGP peer** | BGP router in a different AS | Boundary requiring explicit import/export policies |
| **AS_PATH** | Sequence of ASes traversed by the route announcement per BGP | Helps identify abnormal paths and prevent basic loops |
| **NEXT_HOP** | Next hop to forward traffic per BGP | Governs data-plane path once route is selected and installed |
| **LOCAL_PREF** | Intra-AS policy preference attribute | Can make a customer-learned leaked route win over valid paths |
| **BGP communities** | Policy labels agreed upon by peers | Aid export control but do not force peers to obey |
| **RIB/FIB** | Routing table / active forwarding table | A learned route is not automatically forwarding packets |
| **RPKI/ROV** | Validates **origin AS** prefix rights via ROAs | Does not fully validate transit relationships along AS_PATH |

**Two planes to observe:** the **control plane** (BGP receiving, selecting, advertising routes) and the **data plane** (which router/next hop carries actual traffic). A router may **receive** a leaked route without selecting it as best path; or a route may go out to multiple peers without becoming the active forwarding path everywhere. Never equate "seeing a route in BGP" with "traffic definitely flows down that route."

### 2.1. Why Does BGP Need Explicit Policies?

BGP operates on policy and business agreements between networks. It has no built-in awareness of whether an AS is permitted to **transit traffic between two carriers** or only connect its own prefixes to the Internet.

Controls at the eBGP edge therefore include:

- **Import policy:** which prefixes/AS_PATHs/attributes to accept from a neighbor.
- **Export policy:** which prefixes may be advertised to a neighbor.
- **Business relationship:** whether a neighbor is a customer, provider, or peer.
- **Origin/route validation:** RPKI ROV, prefix filters, and suitable validation signals.
- **Operational safeguards:** max-prefix, change control, monitoring, and incident coordination.

Without **explicit export policies**, a redistribution mistake or overly broad policy can dump routes meant strictly for internal use onto an eBGP session.

## 3. Customer, Provider, Peer, and the Valley-Free Principle

Under standard Internet routing economics:

- A **Customer** pays a **provider** for connectivity via the provider's network.
- A **Provider** delivers connectivity to customers and may offer transit to other networks.
- **Peers** exchange traffic under peering agreements; peering generally **does not obligate** either side to carry traffic between each other's providers or other peers.

By the **valley-free** principle (a common policy model, not an absolute mandate for every contract), an AS generally:

- Can advertise **its own prefixes and customer-learned routes** to customers, peers, or providers per contract and policy.
- Advertises **peer- or provider-learned routes** only to its **customers** when providing transit; typically **never** sends them to another peer/provider.
- Never transits traffic between two providers or two peers without corresponding transit obligations.

### 3.1. Basic Export Matrix

| Learned From | Export to Customer | Export to Peer | Export to Provider |
|---|---|---|---|
| **Own/validly originated prefix** | Often permitted | Often permitted | Often permitted |
| **Customer route** | Generally permitted | Generally permitted | Generally permitted |
| **Peer route** | Generally permitted | **No** under default valley-free | **No** under default valley-free |
| **Provider route** | Generally permitted | **No** under default valley-free | **No** under default valley-free |

**This table is a reference policy**, not an automatic config for every contract. Special transit deals, partial transit, remote peering, IX route servers, or exceptions exist. Every exception must be **documented, approved, scoped, and tested**, rather than assuming a BGP session implies blanket export permission.

### 3.2. Why Is It Called Valley-Free?

A typical AS path climbs **from customer up to provider**, optionally crosses **one peer link**, and descends **down into customer networks** to the destination. Once on the downward leg, unexpectedly climbing back "up" through another provider due to an out-of-policy announcement is a classic red flag to inspect.

~~~mermaid
flowchart LR
    U[Source-side AS] -->|Up to provider| P[Provider AS]
    P -->|Peering if applicable| Q[Peer AS]
    Q -->|Down to customer| D[Destination-side AS]
    L[Multihomed AS] -. Route learned from Provider A .-> B[Provider B]
    B -. Unintended transit via L .-> L
~~~

You cannot detect every route leak just by counting AS hops. **Short or long AS_PATHs do not prove policy compliance**; you need business relationships, export rules, BGP attributes, and propagation evidence.

## 4. Route Leak Example from a Multihomed AS

Suppose organization **AS65020** connects to two providers:

- **AS65010 (Provider A):** provides Internet routes to AS65020.
- **AS65030 (Provider B):** also provides Internet routes to AS65020.
- **AS65020:** only wants Internet connectivity for its own prefixes, **never contracted to provide transit between A and B**.

All ASNs and prefixes below are **simulated study data**, not live networks.

~~~mermaid
flowchart TD
    D[Destination prefix 203.0.113.0/24] --> A[Provider A - AS65010]
    A -->|Validly learned route| C[Enterprise - AS65020]
    B[Provider B - AS65030] -->|Other BGP session| C
    C -. Export error: advertises route learned from A .-> B
    B -. May choose path via customer 65020 .-> C
    C -->|If data plane forwards| A
~~~

**Sequence:**

1. AS65020 learns 203.0.113.0/24 from A.
2. An export-policy bug causes AS65020 to **re-advertise that route to B**.
3. B sees AS_PATH **65020 65010** and treats it as a customer-delivered route.
4. Under B's best-path policy, customer routes often carry **higher LOCAL_PREF** than peer/provider routes, so B may choose the route through AS65020.
5. Traffic toward that prefix can be routed through AS65020, which was never provisioned to absorb that transit load.

### 4.1. Possible Consequences

- **Link congestion:** AS65020 suddenly receives massive transit traffic.
- **Availability loss:** links, firewalls, BGP sessions, or forwarders exhaust capacity.
- **Long, unstable paths:** added latency, packet drops, and routing churn.
- **Unexpected paths:** traffic crosses ASes, countries, or operators unintended by the service owner.
- **Asymmetric routing:** forward and return paths diverge, breaking stateful firewalls, NAT, or monitoring.
- **Privacy exposure:** metadata, addresses, or unencrypted traffic can be observed along unintended paths; **properly configured TLS/VPN still protects content**, yet does not fix wrong routing.

**B is not guaranteed to pick the leaked route:** selection still depends on import filters, RPKI, LOCAL_PREF, alternate paths, and the full decision process. Analysis must inspect BGP RIB, selected routes, downstream exports, and data-plane telemetry.

## 5. Route Leak vs Route Hijack, Route Interception, and Internal Route Leaking

| Phenomenon | Characteristic | Distinguishing Sign |
|---|---|---|
| **BGP route leak** | An AS distributes learned routes beyond permitted scope | Origin AS may **stay valid**, while transit relationship/AS path is wrong |
| **Origin hijack** | An AS originates a prefix as if it owned it without authorization | Origin AS changes; may score RPKI ROV Invalid |
| **Subprefix hijack** | Originating a **more-specific** prefix to attract traffic via longest-prefix match | Prefix length and origin differ from expected; depends on ROA and policy |
| **Route interception** | Traffic is pulled onto an unexpected path yet still forwarded to destination | Requires data-plane evidence, not AS_PATH alone |
| **Route blackholing** | Traffic goes to an unresponsive destination or intentional drop | Must distinguish intentional RTBH from faults; don't assume leak |
| **VRF route leaking** | Importing/exporting routes across routing tables/tenants inside a network | Can be an **intentional architecture** if backed by clear policies and trust bounds |
| **CIDR overlap** | Two sites/tenants connect using duplicate prefixes | Creates routing ambiguity even without any BGP leak |
| **Route redistribution error** | Static/IGP/connected routes enter BGP unintentionally | Causes route leaks if pushed past authorized announcement scope |

**Key distinction:** RPKI ROV primarily validates **prefix–origin AS**. If a route leak **preserves a legitimate origin AS** and merely alters intermediate hops in AS_PATH, RPKI can still report **Valid**. Thus "RPKI Valid" **never guarantees "path is free of route leaks."**

## 6. Common Route Leak Scenarios

RFC 7908 classifies scenarios based on **where routes were learned, to whom they were advertised**, and impact. Recognizable examples include:

| Scenario | Primary Policy Error | Potential Impact |
|---|---|---|
| **Dual-homed customer acts as unintended transit** | Export routes learned from Provider A to Provider B | Pulls heavy traffic across an under-provisioned AS |
| **Peer-to-provider leak** | Export peer-learned routes to another provider | Violates peering agreements, shifts Internet paths |
| **Provider-to-peer leak** | Export provider-learned routes to another peer | AS becomes unintended transit |
| **Full-table/mass-prefix leak** | Broad redistribution/export instead of authorized prefixes | Sharp RIB/FIB growth, heavy control-plane and downstream load |
| **Leaking more-specific or private-use routes** | Mistakenly exporting internal/private-link routes | Traffic shifts onto odd paths, potential service outage |
| **Leak during policy/template edit** | Route-map/prefix-list/role removed, inverted, or misordered | Single deployment floods bad routes to multiple peers |
| **IPv6 AFI/SAFI leak** | IPv4 properly filtered while IPv6 lacks export filter | Bypasses intended policy over IPv6 |

**Caution:** labels and examples here teach recognition; they **do not replace** exact RFC definitions or a specific AS's policy model. When analyzing real incidents, inspect **before/after diffs**, policy propagation, interconnect agreements, and operator disclosures.

## 7. BGP Path Selection: Why Can a Leaked Route Win?

A route leak alters forwarding only if some router **accepts and selects** the leaked path (or re-advertises it so another AS selects it). BGP best-path involves multiple attributes and tie-breakers that vary slightly across vendors.

Commonly involved factors:

- **LOCAL_PREF:** customer routes often get higher economic preference than peer/provider routes.
- **AS_PATH:** path length weighs heavily in many implementations, yet rarely overrides LOCAL_PREF.
- **Origin validation/filters:** routes rejected as RPKI Invalid, disallowed prefixes, or AS_PATH violations never enter selection.
- **Next-hop reachability and IGP cost:** route requires a valid next hop and matching data-plane conditions.
- **Other mechanics:** MED, route reflectors, ECMP, multipath, communities, and device-specific policies.

**Never assume "a longer AS_PATH is automatically ignored."** A leaked route with a long AS_PATH can still win if policy grants it high LOCAL_PREF, while a short path can be dropped right at import policy.

### 7.1. BGP RIB Is Not FIB

| Layer | Verification Question |
|---|---|
| **Adj-RIB-In / received routes** | What did the neighbor send? Did policy block anything before RIB entry? |
| **Local BGP RIB** | Which routes are retained, and which is best path? |
| **Adj-RIB-Out / advertised routes** | What is the router actually advertising to each neighbor? |
| **Routing table / FIB** | Which prefixes are installed for forwarding, via which next hop and interface? |
| **Traffic / flow data** | Is live legitimate traffic actually traversing the unexpected path? |

Devices may not expose **full Adj-RIB-In or Adj-RIB-Out** unless enabled or supported by the platform. Commands showing received/advertised routes vary by vendor and OS version; some show pre-policy vs post-policy differently.

## 8. Core Control: Enforcing Import and Export Per Contract

**A route leak is a route-distribution policy failure.** The primary defense is **explicitly defining accepted prefixes, advertised prefixes, and BGP relationships**.

### 8.1. Edge Export Allowlists

For an enterprise providing no transit to other networks, a clean export policy intends to:

1. Advertise only **prefixes the enterprise is explicitly authorized to originate** and approved routes.
2. Never advertise routes learned from one provider/peer to any other provider/peer.
3. Gate redistribution from connected/static/IGP/iBGP—never "redistribute everything."
4. Enforce a default **deny** rule for unlisted routes.
5. Test both IPv4 and IPv6 across all primary and backup sessions.

### 8.2. Customer/Peer/Provider Import Filters

| Neighbor | What to Check on Import |
|---|---|
| **Customer** | Accept only prefixes within the customer's authorized scope/customer cone; verify reasonable origin and AS_PATH per policy |
| **Peer** | Accept per peering agreement, matching prefix/AS cone and RPKI checks |
| **Provider** | Enforce contracted default/full/partial table scope; strip unexpected routes |
| **IXP route server** | Understand route-server/RS-client model, AS_PATH transparency, and IXP-applied policies |

**Tighter isn't always better blindly**: a legitimate transit-providing customer may announce sub-customer prefixes behind them. Filters must reflect **registry records and contracts**, rather than permitting only a single ASN when the customer operates a genuine customer cone.

### 8.3. Policy Pseudocode for an Enterprise With Upstreams Only

~~~text
# PSEUDOCODE - DO NOT run directly on a router.
# Enterprise AS65020 may only advertise its own prefixes.

neighbor Provider_A:
    relationship = customer-to-provider
    import = approved-provider-routes
    export = ONLY(approved-own-prefixes)
    otherwise = DENY

neighbor Provider_B:
    relationship = customer-to-provider
    import = approved-provider-routes
    export = ONLY(approved-own-prefixes)
    otherwise = DENY

route_learned_from Provider_A:
    never_export_to Provider_B unless explicit, approved transit contract

route_learned_from Provider_B:
    never_export_to Provider_A unless explicit, approved transit contract

log changes, verify advertised-routes, enforce change control
~~~

This is an **intent specification**, not syntax for FRRouting, Junos, IOS, or cloud routers. Translate into vendor-specific route policy and test in an authorized environment. Crucially, an enterprise receiving a **default route** from two providers must **never re-export that default route** to the other provider just because it sits in the local RIB.

## 9. RFC 8212: Default Deny on eBGP Without Policies

RFC 8212 specifies **neither accepting nor advertising routes over eBGP unless explicit import/export policies exist**. The core philosophy is **never letting missing filter configs turn into allow-all propagation**.

By design, ensure:

- **Explicit import policy** on every eBGP session.
- **Explicit export policy** on every eBGP session.
- Alerts whenever a policy is detached, overly broad, or references nonexistent objects.
- Route-advertisement tests inside pre- and post-deploy pipelines.
- Verification of platform support and active semantics; never assume every router enforces RFC 8212 defaults out of the box.

**A well-named policy does not guarantee safety.** A policy named "EXPORT-ONLY-CUSTOMER" can still hide an accidental match-all stanza. Inspect **contents, rule order, fallback actions, and live advertised-routes**.

## 10. BGP Roles and the OTC Attribute Under RFC 9234

RFC 9234 introduces **BGP Roles** and the **Only-To-Customer (OTC)** attribute to help detect and block certain route leaks. The idea is carrying explicit **business-relationship and distribution-direction metadata** rather than trying to infer intent solely from prefixes/origins.

### 10.1. BGP Roles

Two eBGP neighbors can use RFC 9234 role negotiation to verify relationships such as **Provider, Customer, Peer**, plus route-server/route-server-client roles. For example, if one side configures **Provider**, the peer must configure the complementary **Customer** role per protocol semantics.

**Configured roles do not verify legal contracts.** Operators must set them accurately, and both sides require compatible device support.

### 10.2. The OTC Attribute

**OTC** signals that a route **may only be further advertised to customers** under the RFC's rules. For routes learned from providers or peers, OTC helps curb forwarding those routes to non-customer neighbors.

| Component | Benefit | Limitation |
|---|---|---|
| **BGP Roles** | Clarifies relationship on an eBGP session via standard negotiation | Requires accurate role setup and mutual gear/neighbor support |
| **OTC attribute** | Helps detect/block out-of-relationship route propagation | Requires compliant RFC enforcement across participating ASes |
| **Import/export filters** | Constrains prefixes and operational contract scope | Remains mandatory; roles/OTC cannot replace every policy rule |
| **AS-path monitoring** | Flags unusual propagation even when gear lacks OTC support | Alert signal, not automated enforcement |

**Never treat OTC as a "safe route stamp."** Understand exact ingress/egress handling, mixed-upgrade deployments, and neighbors lacking support. Edge cases, route servers, and non-standard transit deals require checking the RFC and vendor docs.

## 11. RPKI, ROV, and Why Valid Routes Can Still Leak

**Resource Public Key Infrastructure (RPKI)** allows IP resource holders to publish **prefix–to–origin AS** authorizations via ROAs (Route Origin Authorizations). **Route Origin Validation (ROV)** uses these records to classify BGP route origins.

| Common State | General Meaning | Guarantees No Route Leak? |
|---|---|---|
| **Valid** | Prefix and origin AS match an active ROA per validation rules | **No.** Intermediate ASes can still propagate the route across wrong relationships |
| **Invalid** | Covering ROA data exists, yet origin/max-length fails | No; route could be a hijack, misconfiguration, or ROA fault |
| **NotFound/Unknown** | No matching ROA data to judge origin validity | No; lacks origin proof and never validates the path |

### 11.1. Illustrative Scenario

Prefix **203.0.113.0/24** is validly originated by AS65040. AS65020 learns it from Provider A and mistakenly exports it to Provider B **without altering origin AS65040**. Against matching ROA data, the leaked path via AS65020 still scores **RPKI Valid**.

**Takeaway:** ROV curbs **origin hijacks**, yet never verifies whether **transit paths honor customer/provider/peer contracts**. Stopping route leaks requires export/import filtering, BGP Roles/OTC where supported, and propagation monitoring.

### 11.2. Additional Controls

- **RPKI ROV on import** under tested policy; avoid treating NotFound as Invalid.
- **IRR/prefix-filter data** with freshness and object-ownership checks; IRR is never absolute truth.
- **AS_PATH policy** aligned to customer cones when reliable data exists; AS_PATH is one signal, never sufficient alone to enforce BGP relationships.
- **BGP communities**, such as NO_EXPORT/NO_ADVERTISE per RFC 1997 where suitable; they help curb propagation per processing rules without replacing edge policy.
- **Max-prefix safeguards** to contain excessive inbound routes; they cannot tell good routes from bad and can tear down sessions.

### 11.3. Notes on Max-Prefix

**Max-prefix** is an operational guardrail, not proof of route validity. If a customer normally announces dozens of prefixes and suddenly sends thousands, the cap can alert or block per platform mechanics. Yet an overly tight cap can **sever valid BGP links** during legitimate growth. Establish baselines, headroom, owners, and recovery plans.

## 12. Internal Network Route Leaks: VRFs and Route Targets

In enterprise operations, **"route leaking"** also refers to **sharing routes across Virtual Routing and Forwarding (VRF) instances** or separate routing tables. This can be an intentional feature granting user groups access to **shared services** like DNS, logging, or patching systems.

Example:

~~~mermaid
flowchart LR
    U[VRF USERS - 10.40.20.0/24] --> F[Policy enforcement / Shared gateway]
    M[VRF MANAGEMENT - 10.40.90.0/27] --> F
    F --> S[VRF SHARED - DNS/Monitoring]
    U --x M
~~~

**Security requirement:** import/export only needed prefixes, enforce paths through appropriate firewalls/ACLs, and verify **return directions**. Creating inter-VRF reachability does not enforce least privilege; traffic may route across without hitting intended firewalls.

### 12.1. Differences Between the Two Meanings of "Route Leak"

| Inter-AS Route Leak | Internal VRF Route Leaking |
|---|---|
| Usually an **incident** where BGP export exceeds business relationships | Often an **intentional config** sharing selected routes |
| **AS/provider/customer/peer** boundary | **VRF/tenant/zone** boundary |
| Detected via BGP propagation, AS_PATH, neighbor policy | Detected via route import/export, route targets, next hops, zones/ACLs |
| Risk: Internet path shift, unintended transit, outage | Risk: unintended cross-zone access or broken internal routing |
| Primary control: eBGP import/export and RPKI/OTC | Primary control: explicit route targets, prefix scope, firewalls, and segmentation |

**Never automatically label** any config mentioning "route-leak" a vulnerability. Cross-check against the approved architecture and flow matrix.

### 12.2. Risks When Leaking Routes Across VRFs

- Accidentally importing a **default route** or management subnet into guest VRFs.
- Exporting overly broad inter-tenant prefixes or creating paths **bypassing firewalls**.
- Inducing **asymmetric routing** that breaks stateful firewalls or NAT.
- Overlapping prefixes, route recursion errors, or unresolvable next hops.
- A route-target edit quietly expanding reachability across cloud/on-prem workloads.

When running EVPN/MPLS VPNs or BGP-based VRFs, **import/export route targets** need tight governance—yet route targets are neither identity authentication nor application-layer authorization.

## 13. Route Leaks in Cloud, VPN, and Hybrid Systems

### 13.1. On-Prem Connections via VPN or Direct Connect/Interconnect

Enterprise networks learn routes across on-prem, partners, VPNs, SD-WAN, and cloud transit. Misconfigured **route propagation** can inject partner prefixes into restricted domains or cause one site to advertise an unintended default route.

For instance, with two cloud links—one primary and one backup—an import/export mistake leaks partner A's routes to site B, detouring traffic through networks never meant to carry transit.

### 13.2. VPCs/VNets and Routing Domains

Cloud route tables, transit gateways, hub-and-spokes, peering, network virtual appliances, and managed VPNs carry distinct semantics. **Never assume every cloud "route propagation" fault is an RFC 7908 BGP route leak**; it may be internal route distribution or route-target error. Inspect **route-originating resources, attachments, associated route tables, propagated route tables, prefixes, next hops, and firewall policies**.

### 13.3. VLANs/Subnets, DNS, Wi-Fi, and Management

A bad route can let **Guest Wi-Fi** reach Management networks or steer app DNS queries to unintended resolvers. Yet **route existence never guarantees permitted traffic** if firewalls/ACLs enforce properly; conversely, **firewalls only protect traffic that actually crosses them**. Investigations must confirm both routing and enforcement.

Especially sensitive targets include DNS resolvers, VPN concentrators, IDS/IPS sensors, log collectors, identity providers, and **out-of-band management** paths. If route shifts break access to these control systems, incident recovery grows far harder.

## 14. Threat Modeling Route Leaks

To threat model, map **routing assets**, **authorized route recipients**, **policy-edit privileges**, **divertible traffic zones**, and **blast radius if a neighbor sends bad prefixes**.

| Asset / Trust Boundary | Threat Scenario | Controls |
|---|---|---|
| **eBGP export to provider** | Exporting full table or routes learned from another provider | Explicit allowlist, policy review, advertised-routes tests |
| **eBGP import from customer** | Customer sends unauthorized provider/peer routes | Prefix/customer-cone filtering, OTC/roles if available, max-prefix |
| **RPKI cache/ROA** | Missing, wrong, or stale origin validation | ROV policy, validator monitoring, and ROA lifecycle |
| **BGP control plane** | Unauthorized policy edits or anomalous sessions | RBAC/MFA, config governance, peer auth where feasible, CoPP |
| **VRF/tenant boundary** | Importing sensitive-zone routes by mistake | Import/export scope, ACLs/firewalls, tests |
| **Cloud transit/VPN** | Propagating prefixes outside contract scope | Attachment/route-table review, IPAM, cloud flow logs |
| **Data plane** | Traffic detouring around intended ASes, links, firewalls, or IDS | Flow telemetry, authorized active checks, path comparison |
| **SOC/NOC telemetry** | Missing leak detection or blind to root cause | Route monitoring, config diffs, ISP notices, event correlation |

**Residual risk:** BGP Roles/OTC and ROV are not deployed by every AS; faults can still originate outside enterprise-controlled networks. Combine **curbing bad outbound routes at your own edge** with **monitoring how your routes appear externally**.

## 15. Monitoring Route Leaks from the Control Plane

### 15.1. Useful Data Sources

- **Router BGP state:** neighbors, received/accepted/best routes, advertised-routes, policy versions, and update logs.
- **RPKI validator state:** Valid/Invalid/NotFound ratios, refresh times, and sync errors.
- **BGP monitoring/route collectors:** public vantage data like **RIPE RIS, RouteViews**, or carrier/monitoring services.
- **Config/change management:** diffs of prefix-lists, route-maps, policy-statements, neighbor roles, route targets, and editors.
- **Flow/traffic telemetry:** bps/pps per interface/peer, NetFlow/IPFIX/sFlow if available, next-hop or traffic-distribution shifts.
- **Application SLIs:** DNS, VPN, HTTPS, API availability, latency, and partner incident reports.

**Limitation:** route collectors see only **routes advertised to and exposed by collector peers**; they do not map every Internet RIB. Seeing no leak at one collector **never proves no leak happened**, just as an unfamiliar AS_PATH alone does not prove a contract violation.

### 15.2. Warning Signals to Watch

| Signal | What to Investigate | Supporting Evidence |
|---|---|---|
| Sudden jump in **export route count** | Match-all policy, bad redistribution, full-table leak | Config diffs, advertised route set, neighbors |
| Customer sends out-of-scope prefixes | Leak or registry/filter error | IRR, prefix ownership, customer cone, contracts |
| New AS_PATH for critical prefixes | Traffic traversing unexpected ASes | Multi-vantage collectors, provider confirmation, local RIB |
| RPKI Valid with bizarre AS path | Route leak still possible | Relationships/roles, propagation, OTC |
| Transit links and router CPU spike | Transit traffic pulled through intermediate AS | Flow logs, interface counters, FIB |
| Spike in BGP updates/withdrawals | Route churn or active policy shifts | Session logs, timestamps, route collectors |
| Route boundary violated | Guest/mgmt/partner VRF sees unexpected prefixes | VRF route tables, route targets, enforcement |
| Latency/packet loss after policy change | Under-provisioned or asymmetric new path | Authorized traceroute, path telemetry, app SLIs |

### 15.3. Baseline Before Alerting

Baselines should track **per neighbor/AFI/SAFI, prefix sets, advertised route counts, common AS_PATHs, and traffic volume**. A provider changing peering policy, running link maintenance, or doing valid traffic engineering shifts AS_PATHs. Alerts should tie to **real impact and concrete changes**, not merely hop-count bumps.

## 16. Read-Only BGP Control-Plane Analysis

Examples below are **illustrative**. Run only on routers or labs you are authorized to access; exact commands and output depend on software/vendor. Early in triage, **never run clear BGP, shut down neighbors, edit policies, or touch redistribution** "just to see."

### 16.1. FRRouting vtysh Examples

~~~bash
# Check eBGP status and route counts under IPv4 address family
vtysh -c 'show bgp ipv4 unicast summary'

# View BGP paths for a documentation prefix (only if present in lab)
vtysh -c 'show bgp ipv4 unicast 203.0.113.0/24'

# View routes advertised to a lab neighbor (substitute matching neighbor IP)
vtysh -c 'show bgp ipv4 unicast neighbors 192.0.2.1 advertised-routes'

# Inspect OS routing tables actively in use
ip route
ip -6 route
~~~

`advertised-routes` and visibility into received-routes/adjacency depend on FRR config and version. Never treat single-command output as absolute proof policy is enforced at every hop.

### 16.2. Conceptual Commands for Other Router CLIs

~~~text
# Syntax represents tasks to look up in vendor CLI, NOT literal universal commands.
show BGP neighbors and session states
show routes received or accepted from a specific peer
show routes advertised to a specific peer
show best path and associated AS_PATH, NEXT_HOP, LOCAL_PREF
show route-policy / prefix-list match and counters
show RPKI origin-validation state
show FIB route and interface/next hop
show BGP update, change and session logs
~~~

**Crucial distinction:** **imported** routes and **exported** routes per neighbor are separate sets. Most route-leak bugs live in export policies; reading the main routing table alone misses them.

### 16.3. Authorized Data-Plane Checks

~~~bash
# Check route from Linux host/router to an authorized test destination
ip route get 203.0.113.24

# Inspect IPv6 routes if lab uses them
ip -6 route

# Observe interface traffic/error counters
ip -s link show
~~~

For real Internet routes, inspect traceroute/flow telemetry **from authorized vantage points**. Yet traceroute is skewed by ACLs, ICMP rate limits, ECMP, MPLS, NAT, and asymmetric paths; it **never proves the complete AS-level path**. Correlate with BGP RIBs and carrier data.

## 17. Incident Investigation: Illustrating a Bad Export Policy Change

### 17.1. Context

Enterprise AS65020 holds eBGP peering with Provider A (AS65010) and Provider B (AS65030). Under approved policy, it exports only its own prefixes. After a change window, B starts observing numerous prefixes originated by ASes other than 65020 via AS_PATH **65020 65010 ...**.

### 17.2. Signals That May Surface

| Synthetic Time | Source | Observation |
|---|---|---|
| 09:00 | Change management | New route-policy version deployed |
| 09:03 | Router AS65020 | Advertised-route count to B spikes abnormally |
| 09:05 | Provider B | Routes received from customer AS65020 exceed profile |
| 09:07 | Monitoring | BGP collector spots new AS_PATH traversing 65020 |
| 09:09 | NOC | Link to B saturates; packet drops appear |
| 09:11 | SRE | VPN or API latency jumps from asymmetric paths |

**This is a simulated timeline.** Real analysis must reconcile timestamps, config versions, why route counts jumped, whether B accepted/selected them as best path, and user-facing impact.

### 17.3. Investigation Questions to Answer

1. Where were the suspected leaked routes **learned**, to **which neighbors** were they advertised, and are they out of contract?
2. Did prefix and origin AS stay unchanged while only **transit AS_PATH** shifted?
3. Did the router **actually export** routes to B post-policy, or do they sit only in local RIB?
4. Did B **receive/accept/select** the routes, or did its import filters drop them?
5. Is live traffic transiting AS65020, causing congestion, latency, or dropped sessions?
6. Which **change**, actor/owner preceded the event, and which version serves as rollback?
7. Were **IPv6** or VRF/cloud propagation affected simultaneously?

When reporting incidents, separate **suspected leak**, **confirmed policy violation**, and **observed traffic impact**. These are distinct tiers of conclusion.

## 18. Route Leak Response Runbook

### Phase 0 — Pre-Incident Readiness

1. Keep inventories of **AS/ASNs, peering/provider/customer relationships, sessions, prefix scope, IPv4/IPv6, and policy owners**.
2. Maintain **versioned import/export policies**, authorized prefix lists, and pre-deploy tests.
3. Assign clear contacts across NOC, SOC, Network Engineering, ISPs, and partners.
4. Integrate **BGP session/update logs, advertised-route counts, RPKI state, collector alerts, flow telemetry, and service SLIs**.
5. Prepare change-controlled rollback, out-of-band management, and single-uplink loss plans.

### Phase 1 — Detection and Verification

- Record timestamps, prefixes/AFI/SAFIs, neighbors, and abnormal AS_PATHs.
- Compare **approved policies** against actual received/advertised routes.
- Check **RPKI Valid/Invalid/NotFound**, without treating ROV as the sole verdict.
- Confirm whether it is an inter-AS route leak or an authorized route-target/VRF import.
- Assess **user-facing** impact rather than watching BGP graphs alone.

### Phase 2 — Authorized Containment and Mitigation

If unintended export is confirmed, the primary fix is typically **restoring the proper export policy and stopping bad announcements** at the source. Fixes trigger BGP withdrawals/updates and wide path shifts, so follow an **approved runbook** with rollback and ISP/neighbor coordination.

| Decision-Level Action | Benefit | Risks to Assess |
|---|---|---|
| Restore pre-change export allowlist | Stops out-of-scope announcements per approved policy | Hasty edits could pull valid routes if baseline is stale |
| Add inbound filtering at affected provider/peer | Curbs impact while downstream still holds leaked routes | Needs provider coordination and customer-prefix checks |
| Narrow redistribution/route targets | Cuts off bad route injection into BGP/VRF | Can disrupt services relying on those routes |
| Expire/revoke temporary policy exceptions | Reduces blast radius | Must confirm original exception purpose |
| Emergency BGP session shutdown | Halts propagation when policy control fails | **Major trade-off:** can drop Internet, VPNs, or multiple services |
| Coordinate path handling with provider | Helps block out-of-scope propagation | Must confirm what the provider took and forwarded |

**Never blindly execute clear BGP, shutdown sessions, or tweak LOCAL_PREF in production** just from spotting an odd AS_PATH. Those actions can trigger worse outages or hinder recovery.

### Phase 3 — Monitor Withdrawals and Recovery

Once policy is fixed, old routes require **convergence time** depending on how downstream networks handle BGP updates. Track:

- Post-fix **advertised/accepted** prefix counts returning to normal scope.
- Multi-vantage BGP collectors no longer seeing the unintended path where covered.
- Downstreams/providers confirming leaked routes were withdrawn or deselected.
- **FIB/flow data** showing no more unexpected transit traffic.
- Packet drops, latency, DNS/VPN/API SLIs recovering.
- Legitimate prefixes remaining advertised and reachable across primary/backup uplinks.

**Never declare an incident closed just because a BGP session says Established.** Sessions stay up seamlessly while export policies remain broken.

### Phase 4 — Postmortem

Summarize **root cause, policy version, affected prefixes/neighbors/ASes, data-plane impact, time-to-detect, mitigation choices, time-to-recover, and residual risks**. Add CI tests, policy linting, peer-role checks, RPKI, monitoring, and carrier-coordination updates where needed.

~~~mermaid
flowchart TD
    A[Alert: abnormal route/path/advertised count] --> B[Check policy and neighbor relationship]
    B --> C{Out-of-scope export/import verified?}
    C -- No --> D[Correlate collectors, provider, RIB, and change log]
    D --> B
    C -- Yes --> E[Preserve evidence, gauge impact, align owners]
    E --> F[Restore right policy / coordinate upstream per approval]
    F --> G[Track withdrawals, best path, FIB, and traffic]
    G --> H{Routes right and services recovered?}
    H -- No --> E
    H -- Yes --> I[Postmortem, regression tests, prevent recurrence]
~~~

## 19. Testing Defenses Without Creating Real Route Leaks

**Never announce full tables, unowned prefixes, or fake routes to the Internet to "test."** BGP actions ripple across networks outside your control. Test inside **isolated labs, policy simulators, RIB snapshots, and config diffs**, or run pre-approved carrier exercises.

### 19.1. Reference Test Matrix

| Test | Scenario | Expected Result | Evidence |
|---|---|---|---|
| **T-01** | Enterprise exports own prefixes to two providers | Only approved prefixes advertised | Adj-RIB-Out/advertised route set |
| **T-02** | Route learned from Provider A checked for export to Provider B | A's routes never exported to B without transit contract | Policy test and advertised routes |
| **T-03** | Customer sends unauthorized provider/peer routes in lab | Import policy rejects | Neighbor policy counters and local RIB |
| **T-04** | RPKI Invalid route in test environment | ROV applies approved action | Origin validation state and route decision |
| **T-05** | RPKI Valid route violating simulated valley-free | Relationship monitor/defense still catches it | Role/OTC, relationship policy, or alert |
| **T-06** | Missing import/export policy on test session | Default deny per design standard | Router config and test output |
| **T-07** | Max-prefix exceeded in lab | Alert/protection behaves as designed without prod impact | Logs, thresholds, and failback test |
| **T-08** | Policy edited on IPv4 and IPv6 | Neither address family advertises out of scope | Per-AFI advertised routes |
| **T-09** | Intentional route leak between Users and Shared Services VRFs | Only needed prefixes imported; traffic hits policy gateway | VRF tables, ACL/firewall logs |
| **T-10** | Attempted route-target edit between tenants in lab | No cross-tenant path opened violating policy | Route targets, route tables, reachability |
| **T-11** | Abnormal export-policy event simulated via logs | Alert shows neighbor, prefix, version, and owner | SOC/NOC alert, ticket, and timeline |
| **T-12** | Restore prior policy version in lab | Valid prefixes stay up; out-of-scope routes purged | CI test, RIB/FIB snapshots |
| **T-13** | One collector misses route while provider reports seeing it | System avoids false-negative conclusion from one source | Multi-vantage checks and provider confirmation |
| **T-14** | Data plane shifts after policy edit | Real paths never bypass critical firewalls/IDS | Flow logs, FIB, service SLIs |

### 19.2. Illustrative Policy-as-Code Structure

~~~yaml
# Intended policy for review/CI; not router syntax.
bgp_edge_policy:
  local_asn: 65020
  role: "enterprise-customer-no-transit"
  own_prefixes:
    ipv4: ["198.51.100.0/24"]
    ipv6: ["2001:db8:20::/48"]
  peers:
    - name: "provider-a"
      asn: 65010
      relationship: "provider"
      import: "approved-provider-routes"
      export: "only-own-prefixes"
    - name: "provider-b"
      asn: 65030
      relationship: "provider"
      import: "approved-provider-routes"
      export: "only-own-prefixes"
  safeguards:
    default_import: "deny-without-explicit-policy"
    default_export: "deny-without-explicit-policy"
    check_ipv4_and_ipv6: true
    require_change_owner: true
    max_prefix: "tuned-per-neighbor-not-a-static-global-number"
    rpki_rov: "follow-approved-policy"
    bgp_roles_otc: "enable-only-when-roles-and-support-validated"
  regression_tests:
    - "never-export-provider-a-learned-routes-to-provider-b"
    - "never-export-provider-b-learned-routes-to-provider-a"
    - "export-only-approved-own-prefixes"
    - "verify-advertised-routes-per-neighbor-and-afi"
~~~

Prefixes and ASNs here are purely **internal illustrations**. Production policies require truly owned prefixes, real neighbor relationships, and platform-specific compilers/configs. **A policy-as-code file helps only if deployed configs and actual advertised RIBs match the policy**.

## 20. Operational Scenarios and Reasoning

### Scenario A — Provider Sees Exported Route Spike After New Config

**Symptom:** post-deploy, prefixes exported to one provider surge sharply while the BGP session stays Established.

**Analysis:** inspect change diffs, match sequences, prefix-lists, redistribution, and advertised-routes. Separate valid customer-cone routes from provider/peer-learned routes. Restore verified export policy under procedure once out-of-scope export is confirmed, coordinating withdrawals with the provider.

**Lesson:** BGP session health says nothing about route-policy accuracy.

### Scenario B — RPKI Valid Yet Abnormal AS_PATH

**Symptom:** a critical prefix holds a valid origin AS, yet a customer-only AS suddenly appears as transit between two providers.

**Analysis:** inspect relationships, OTC/roles (if deployed), AS_PATH, multi-vantage collectors, import/export policies, and flow telemetry. **ROV Valid checks origin only**, so never rule out a route leak.

### Scenario C — Cloud Guest Network Reaches Management Network

**Symptom:** a VRF/VPC route propagation rule exposes Management routes to Guest.

**Analysis:** this is **internal route leaking** or policy-routing error, not necessarily an inter-AS leak. Inspect attachments, route targets, route tables, ACLs/firewalls, and forward/return paths. Fix both route propagation and enforcement rather than patching one temporary entry.

### Scenario D — Max-Prefix Tears Down an eBGP Session

**Symptom:** a provider legitimately expands prefixes or a customer grows; your router hits max-prefix and triggers protection, dropping traffic.

**Analysis:** verify approved changes, real prefix counts, baselines, and threshold logic. Never raise thresholds blindly "just to keep the session up"; retain abnormal-count alerting.

### Scenario E — IPv4 Clean Yet IPv6 Shows Strange Paths

**Symptom:** IPv4 route policy blocks export leaks cleanly while IPv6 still re-advertises neighbor-learned routes out of scope.

**Analysis:** inspect **IPv6 AFI/SAFI, prefix-sets, neighbor export policies, IPv6 RPKI, and IPv6 advertised-routes**. Regression tests must run per address family.

### Scenario F — Route Collector Misses Fault While Users Still Lag

**Symptom:** NOC sees latency spikes and a provider reports receiving bad routes, yet a public collector records no weird AS_PATH.

**Analysis:** collectors have **limited vantage points**; they may miss that peer or not see unselected/unpropagated routes. Check local/provider RIBs, flow data, FIBs, and change timelines.

## 21. Checklist for Protecting Routing Against Route Leaks

- [ ] Document all ASNs, owned prefixes, AS business relationships, and owners for every eBGP session.
- [ ] Enforce **explicit import/export policies** on all neighbors per address family; never allow-all by default.
- [ ] Non-transit enterprises export only **approved prefixes**, never routes learned from another provider/peer.
- [ ] For ISP/customer networks, base import filters on authorized prefixes and true customer cones.
- [ ] Review static/IGP/connected redistribution and all default-route variants.
- [ ] Apply appropriate **RPKI ROV**, recognizing Valid does not prove leak-free paths.
- [ ] Evaluate **BGP Roles/OTC per RFC 9234** where devices and neighbors support them, setting matching roles.
- [ ] Configure max-prefix and abnormal route-count alerts per neighbor baseline, not one static global cap.
- [ ] Test **IPv4/IPv6**, primary/backup peerings, route servers, VPN/cloud, and redistribution paths.
- [ ] Monitor **received/accepted/advertised routes**, AS_PATH, policy versions, updates/withdrawals, and origin validation.
- [ ] Monitor from **multiple sources/vantage points** and coordinate with providers rather than relying on one collector.
- [ ] Cross-check control plane against FIB/flow data, packet loss, DNS/VPN/API availability, and firewall/IDS paths.
- [ ] Restrict BGP policy-edit rights with MFA/RBAC, peer-mgmt security, and configuration auditing.
- [ ] Use policy-as-code or diff reviews and regression tests prior to deployment.
- [ ] Never leak default routes or sensitive routes across VRFs/tenants/zones without firewalls/ACLs.
- [ ] Maintain runbooks for verification, export-policy restoration, and provider coordination before touching prod.
- [ ] Keep rollback plans, out-of-band management, and single-session loss contingencies ready.
- [ ] Preserve timelines, config versions, propagation logs, and real impact evidence for postmortems.
- [ ] Re-verify routes after failovers, provider swaps, customer growth, cloud transit edits, or route-target changes.

## 22. Self-Check Questions

**1. How does a route leak differ from an origin hijack?**  
A route leak propagates routes out of scope even while origin AS may stay accurate; an origin hijack announces a prefix as an unauthorized origin. Both can overlap in complex incidents.

**2. Should a dual-homed enterprise advertise Provider A's routes to Provider B?**  
Normally **no** unless contracted to supply transit. Exports should allow only owned prefixes or approved scope.

**3. Why doesn't RPKI Valid prove there is no route leak?**  
ROV checks prefix and origin AS; it does not fully validate business relationships or every intermediate AS along AS_PATH.

**4. Is valley-free an absolute technical rule for all networks?**  
No. It is a common routing-relationship model; specialized peering/transit contracts differ. Always check the concrete policies of involved ASes.

**5. What problem do BGP Roles/OTC solve?**  
They clarify neighbor relationships and curb propagating routes to inappropriate neighbors per RFC 9234. They require mutual support and accurate config, without replacing import/export policies.

**6. Why can an Established BGP session still be leaking routes?**  
Established means only that the BGP session is active; active policies may still export unauthorized routes.

**7. Does max-prefix stop all route leaks?**  
No. A leak of just a few prefixes can still harm traffic; max-prefix catches huge volume spikes and can tear down sessions if mis-tuned.

**8. Does a route appearing in the BGP RIB mean it is forwarding traffic?**  
Not yet. Check best path, FIB, next hop, and flow data; a router may hold a route without selecting it.

**9. Is VRF route leaking always a vulnerability?**  
No. Sharing routes across VRFs can serve DNS or shared services. Problems occur when it exceeds scope, skips trust boundaries, or lacks enforcement.

**10. Why shouldn't you immediately clear an eBGP session upon seeing an unfamiliar AS_PATH?**  
The route might be a valid change, and resetting sessions can knock out Internet/VPN connectivity or impact multiple networks. Collect evidence, check policy, and coordinate per runbook.

## 23. References

- [RFC 7908 — Problem Definition and Classification of BGP Route Leaks](https://www.rfc-editor.org/rfc/rfc7908): definition and taxonomy of BGP route leaks.
- [RFC 9234 — Route Leak Prevention and Detection Using Roles in UPDATE and OPEN Messages](https://www.rfc-editor.org/rfc/rfc9234): BGP Roles and OTC.
- [RFC 8212 — Default External BGP (EBGP) Route Propagation Behavior without Policies](https://www.rfc-editor.org/rfc/rfc8212): requiring explicit eBGP import/export policies.
- [RFC 7454 — BGP Operations and Security](https://www.rfc-editor.org/rfc/rfc7454): secure BGP operations and defenses.
- [RFC 4271 — A Border Gateway Protocol 4 (BGP-4)](https://www.rfc-editor.org/rfc/rfc4271): BGP protocol foundations and attributes.
- [RFC 6811 — BGP Prefix Origin Validation](https://www.rfc-editor.org/rfc/rfc6811): RPKI-based route origin validation model.
- [RFC 6480 — An Infrastructure to Support Secure Internet Routing](https://www.rfc-editor.org/rfc/rfc6480): RPKI architecture overview.
- [RFC 1997 — BGP Communities Attribute](https://www.rfc-editor.org/rfc/rfc1997): communities mechanism and distribution-control values.
- [MANRS — Mutually Agreed Norms for Routing Security](https://www.manrs.org/): community best practices for filtering, anti-spoofing, coordination, and routing validation.
- [RIPE RIS — Routing Information Service](https://ris.ripe.net/): public BGP observation vantage points.
- [University of Oregon RouteViews](https://www.routeviews.org/): routing collection data for observation and analysis.

**Remember:** a route leak is an **out-of-policy route-advertisement issue**, not necessarily origin spoofing. Effective defense rests on **clear customer/provider/peer relationships, import/export allowlists, RPKI ROV paired with path controls, BGP Roles/OTC where supported, and multi-angle propagation monitoring**. During incidents, verify **both control plane and data plane**, protect valid routes, and coordinate carrier fixes rather than running blind production BGP edits without evidence.
