# BGP Security

**BGP security** (securing Border Gateway Protocol) is the set of principles, policies, and operational mechanisms designed to **restrict who can establish BGP sessions, which routes are accepted or advertised, and how to detect and respond when routing information deviates**. A central goal is keeping traffic on approved paths while reducing the likelihood of outages, unintended traffic diversion, or routing information leaks across networks.

**Border Gateway Protocol (BGP)** routes between Autonomous Systems (**AS**) and is also used across large infrastructures such as data centers, service-provider backbones, cloud interconnects, and hybrid networks. Unlike a firewall that decides whether a specific connection may pass, BGP determines **the path used to carry packets to a prefix**. If a route is announced or selected improperly, other defense layers may inspect traffic at unexpected locations—or miss it altogether.

Within the **SECURITY_NETWORK_SECURITY** module, BGP security forms part of network defense alongside segmentation, firewalls, VPNs, IDS/IPS, access controls, DNS, Wi-Fi, and cloud. **BGP does not cryptographically authenticate prefix ownership nor encrypt user data** simply because two routers hold a peering session. Effective defense combines route policies, route origin validation, session protection, monitoring, and change management.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the roles of ASN, IP prefix, BGP peer, UPDATE, AS_PATH, NEXT_HOP, and key routing attributes.
2. Distinguish **prefix hijacks**, **more-specific hijacks**, **route leaks**, and accidental BGP misconfigurations.
3. Design **import/export policies** aligned with customer, provider, and peer relationships under least privilege.
4. Explain **RPKI**, **ROA**, **Route Origin Validation (ROV)**, and the three outcomes: Valid, Invalid, and NotFound.
5. Distinguish ROV validating **origin AS** from technologies or mechanisms evaluating the **AS path**.
6. Apply BGP session controls: peer ACLs, TCP authentication when supported, GTSM, control-plane protection, and prefix limits.
7. Build monitoring for BGP announcements/withdrawals, route churn, RPKI state, and anomalous route changes.
8. Author a runbook for handling route leaks/hijacks, including safe lab testing and rollback.

## 2. How BGP Works Conceptually

### 2.1. Autonomous Systems and ASNs

An **Autonomous System** is a collection of IP networks under a unified routing administration policy in the BGP context. An **Autonomous System Number (ASN)** identifies an AS during routing exchanges. Both public ASNs and ASNs reserved for private or documentation use exist.

For example, an enterprise operates its own AS and connects to two ISPs. Edge routers exchange routes with ISP routers; based on received routes and local policy, the enterprise selects outbound paths. The enterprise advertises only the prefixes it is authorized to originate so partners know how to deliver traffic to its services.

**BGP is not cryptographic proof that an AS is permitted to announce a prefix.** Without filtering and origin validation, a peer can transmit inaccurate or unauthorized routing information.

### 2.2. Components of a BGP Route

| Component | Meaning | Security Relevance |
| --- | --- | --- |
| **NLRI / IP prefix** | Advertised address range, e.g., 203.0.113.0/24 | Which prefixes could be announced falsely or too specifically? |
| **AS_PATH** | Sequence of ASes carried in route info | Aids loop prevention and path policy; lacks default cryptographic signatures over the full chain |
| **NEXT_HOP** | Next-hop address for forwarding | Must fit topology; avoid unreachable or unauthorized next hops |
| **LOCAL_PREF** | Intra-AS preference attribute for path selection | Local policy errors can divert traffic |
| **MED** | Hint for selecting an entry point in certain scenarios | Not a mechanism proving route safety |
| **Communities** | Policy labels/directives passed by agreement | Can trigger export, preference, or blackhole actions remotely; filter by source |
| **ROUTE SOURCE / neighbor** | Peer and learning direction | Must distinguish routes from customers, providers, or peers |
| **RPKI origin state** | Valid, Invalid, NotFound from ROA checks | Helps assess whether the origin AS is authorized by the resource holder |

**Important distinction:** the BGP **ORIGIN** attribute (IGP/EGP/INCOMPLETE) **is not** the **origin AS** concept in RPKI Origin Validation. In ROV, "origin" refers to the AS originating the prefix per AS_PATH and BGP origin determination rules, not the ORIGIN attribute value.

### 2.3. BGP Sessions and UPDATE Exchanges

BGP typically uses **TCP port 179** to establish sessions between routers. Once established, peers exchange capabilities, attributes, and **UPDATE** messages to advertise or withdraw routes.

A route is not automatically installed in the forwarding table simply because a peer sent an UPDATE. The router also evaluates **import policy**, attribute validity, next-hop reachability, best-path selection, and other deployment conditions.

~~~mermaid
sequenceDiagram
    participant A as Enterprise router
    participant B as ISP router
    A->>B: TCP connection / BGP session setup
    B-->>A: OPEN and session confirmation
    Note over A,B: Exchange capabilities, transition to active session
    B-->>A: UPDATE: prefix + path attributes
    Note over A: Import policy / RPKI / route selection
    A-->>B: UPDATE / withdrawal per export policy
    Note over A,B: Routes adjust per updates and policy
~~~

This diagram is an educational simplification: real session setup involves FSM states, KEEPALIVEs, notifications, and capability negotiation. **Establishing a TCP session does not mean a peer is allowed to advertise any arbitrary prefix**.

## 3. eBGP, iBGP, and Trust Boundaries

- **eBGP (External BGP)**: exchanges routes across different ASes. Here, business-relationship policies and prefix scoping must be strictly enforced.
- **iBGP (Internal BGP)**: distributes BGP info among routers within the same AS. Requires protecting sessions, route reflectors, next hops, policies, and internal control permissions.
- **BGP route reflector (RR)**: reduces the number of iBGP sessions required in large networks. An RR is a critical control-plane component: misconfiguration or compromised admin access can cause wide-scale disruption.

Notably, **trust depends on the information source and network relationship**, not merely the protocol name. Routes learned from a cloud partner, transit customer, MPLS provider, or internal router each need policies matched to that boundary.

If an enterprise connects to two ISPs, receiving a default route from each ISP may be desired; accepting or re-advertising **unbounded prefixes** can far exceed business needs and hardware capacity.

## 4. Major BGP Security Risks

### 4.1. Prefix Hijacking

**Prefix hijacking** occurs when an AS advertises a prefix it is not authorized to originate under active authority and policy. It may stem from malicious intent or misconfiguration. When other networks accept the bad route, traffic to that prefix can suffer:

- **Loss of connectivity / blackholing**, if the route leads somewhere unable to serve it.
- **Diversion**, if traffic is routed through unintended infrastructure.
- **Unauthorized interception or monitoring** under specific network models and conditions.

Not every origin AS change is an attack: **multi-origin AS (MOAS)** can be legitimate in multi-homed networks or redundancy designs. Always verify against prefix ownership and routing plans.

### 4.2. More-Specific Prefix Hijack

In IP routing, **longest-prefix match** dictates that a more-specific route is generally preferred for covered addresses, provided it is installed in the forwarding table and permitted by policy. Thus, an unauthorized announcement of **203.0.113.0/25** can impact part of the traffic destined for **203.0.113.0/24** announced by another AS.

**A more-specific advertisement is not inherently an attack.** Legitimate traffic engineering may use more-specific prefixes within authorized limits. What requires verification is announcement authority, origin, export policy, and prefix lengths accepted by receiving networks.

### 4.3. Route Leak

A **route leak** occurs when routing information is advertised past the policy boundaries or network relationships it is supposed to respect. For instance, an AS learns routes from provider A and advertises them to provider B even though it is **not authorized to act as transit** between the two providers.

A route leak can cause forwarding loops, congestion, outages, or traffic path shifts. **RPKI Origin Validation can still score a leaked route as Valid**, because the prefix's origin AS remains right; the flaw lies in the **propagation path**, not solely the origin.

### 4.4. Misconfiguration and Policy Manipulation

Common root causes include:

- Overly broad route maps lacking prefix allowlists.
- Mistyped peer addresses, remote ASNs, or customer/provider policies.
- Exposed router credentials leading to out-of-process BGP policy edits.
- Accidental advertisement of internal routes, default routes, or unapproved prefixes.
- Altered BGP *communities* causing unintended route propagation.
- Changes to next hop, LOCAL_PREF, or route reflectors breaking reachability.
- Publishing faulty ROAs or mismanaging RPKI keys, causing unintended Invalid classifications.

**BGP security must defend against operational errors as well**, since an erroneous change can cause impacts similar to a security attack.

## 5. Threat Model: Assets, Trust Points, and Consequences

| Asset / Component | Risk Vector | Potential Consequence | Priority Controls |
| --- | --- | --- | --- |
| Public IP prefixes | External peer makes unauthorized announcement | Hijack, traffic loss, origin shift | ROA/ROV, prefix filtering, external monitoring |
| eBGP customer edge | Customer sends out-of-scope routes | Route leak, table growth | Source-based import filters, max-prefix, ROA/IRR |
| eBGP provider/peer edge | Received routes are wrong or leaked | Path shift, congestion | ROV, role-based policy, route monitoring |
| Router control plane | TCP sessions and traffic hitting CPU | Peer resets, DoS, rogue sessions | Peer ACLs, session auth where suitable, CoPP, GTSM |
| BGP route reflector | Misconfiguration or admin takeover | Widespread internal routing degradation | IAM/AAA, change control, monitoring, and redundancy |
| RPKI validator/cache | Stale ROA data or lost connectivity | Bad route selection/ROV disruption per policy | HA, fresh data, telemetry, approved fail-policy |
| Cloud/hybrid edge | Prefix advertisements via VPN/direct connect | Cross-environment route leak, reachability shift | Import/export, route limits, segmentation, IAM, monitoring |

**BGP governs the control plane and data-plane paths.** Having valid routes does not replace firewalls/IDS/IPS; having proper firewalls does not prove Internet routes follow the intended path.

## 6. Import Policy and Export Policy: Which Routes Are Trusted?

### 6.1. Import Policy

**Import policy** evaluates routes received from a peer before they can influence the routing table. A typical filter checks:

- Specific prefixes or prefix sets acceptable from that peer.
- Prefix-length bounds to block unauthorized overly specific announcements.
- Origin validity via **RPKI ROV** when data supports it.
- AS_PATH and route traits inconsistent with the relationship.
- Received prefix counts, rate of change, and anomalous conditions.
- Bogon/special-use prefixes in context, preventing accidental learning or announcement of addresses that do not belong on the Internet.

**Never trust all prefixes sent by a peer based solely on its IP or ASN.** A misconfigured peer can still send syntactically valid routing updates for prefixes it has no right to advertise.

### 6.2. Export Policy

**Export policy** controls which routes a router sends to a peer. It is a critical defense against **self-inflicted route leaks**.

For example:

- An enterprise not providing transit should not advertise routes learned from ISP A to ISP B.
- A transit provider should verify policies never export internal private/infrastructure routes to the Internet.
- A customer should send only its own prefixes or prefixes it is explicitly authorized to pass to its provider.

### 6.3. Customer, Provider, and Peer Relationships

In the standard Internet routing economics model used in education:

| Export Target | Routes Typically Permitted to Export | Rationale |
| --- | --- | --- |
| **Customer** | Own AS routes and valid routes learned from customers, peers, and providers per transit agreement | Provider supplies forwarding service to the customer |
| **Provider** | Own AS routes and authorized customer routes | Avoid becoming free transit between two providers |
| **Peer** | Own AS routes and authorized customer routes | Peering generally excludes forwarding routes from other providers/peers |

These are **typical principles**, not universal mandates for every agreement. Specialized relationships, distinct transit services, or bespoke commercial policies exist; enforcement must follow **actual contracts and approved rights**.

### 6.4. Route Leak Example

~~~mermaid
flowchart LR
    PA["Provider A"] -->|"Routes learned from A"| E["Enterprise AS: non-transit"]
    E -. "Wrong export, unauthorized" .-> PB["Provider B"]
    PB -->|"Propagates if unfiltered"| T["Other ASes"]
    E -->|"Export only authorized prefixes"| OK["Correct route policy"]
~~~

If the enterprise is not authorized for transit, routes learned from A **must not** be forwarded to B. The fault here is the **propagation path**, even if the prefix's origin AS in routes from A is completely legitimate.

## 7. Prefix Filtering, AS_PATH Filtering, and Table Limits

### 7.1. Relationship-Based Prefix Allowlists

When receiving prefixes from a customer, maintain a **list of truly authorized prefixes** based on registries, IRR, RPKI, contracts, and organizational governance. Never grant broad trust based solely on the sender.

For non-transit networks, export policy should tightly restrict advertisements to enterprise prefixes and approved services. When uplinks serve multiple products, policies must distinguish peers and IPv4/IPv6 address families.

### 7.2. Prefix Length

A prefix-filter rule can specify:

- Accepting only **exact** prefixes in the allowlist.
- Or allowing more-specifics **within bounds** if the business truly requires traffic engineering.
- Rejecting overly short/long prefixes per Internet transit policy and address type.

**There is no single absolute prefix-length rule right for every network.** Common Internet thresholds differ between IPv4, IPv6, products, peering purposes, and upstream policies. Align with real operational requirements rather than picking one threshold and treating it as complete security.

### 7.3. AS_PATH Filtering

AS_PATH informs a router which ASes appear in the advertised BGP path. Rules can reject routes containing unexpected ASNs, suspicious structures, or peering-agreement violations.

However, **standard AS_PATH is not cryptographically authenticated end-to-end**. A router capable of sending untrusted UPDATEs can fabricate AS_PATH data; AS_PATH regexes are not proof of a safe route.

### 7.4. Maximum Prefix Limits

**Max-prefix** caps the number of routes a peer may send or the count tracked within supported scope. When exceeded, the device can warn, reject extra routes, tear down the session, or take other actions.

Pros: reduces table-overflow risks and mass-advertisement errors. Cons: overly low limits can **drop legitimate peering as the Internet table grows or services expand**.

Before configuring, document:

1. Does the peer deliver a **full table**, default route, or filtered prefix set?
2. Is max-prefix counted **before or after policy** on the active platform?
3. Is there a warning threshold before the hard limit?
4. When hit, does the session reset, shut down, or only log?
5. What are the auto-recovery mechanics and rollback steps?

## 8. RPKI: Validating Origin AS Announcement Authority

**Resource Public Key Infrastructure (RPKI)** is a public-key infrastructure linking Internet number resources (IP prefixes, ASNs) to resource certificates and signed objects. A key routing-security application of RPKI is the **Route Origin Authorization (ROA)**.

A **ROA** states that a resource holder has **authorized an ASN to originate** a prefix, up to a declared maximum prefix length (*maxLength*).

**Route Origin Validation (ROV)** uses ROA data verified by an RPKI validator to assess the origin validity of a BGP route.

~~~mermaid
flowchart TD
    H["IP resource holder"] --> ROA["ROA: prefix, ASN, maxLength"]
    ROA --> PKI["Signed RPKI object repository"]
    PKI --> V["RPKI validator/cache"]
    V --> VP["Validated ROA Payloads / verified origin data"]
    VP --> RTR["Protocol delivering validator data to router"]
    RTR --> BR["BGP router: Route Origin Validation"]
    BR --> P{"ROV result"}
    P -->|Valid| A["Policy may accept"]
    P -->|Invalid| D["Policy may reject"]
    P -->|NotFound| N["Apply separate policy for unknown origin"]
~~~

**Key limitation:** ROV checks only the **origin AS tied to a prefix**; it does not validate the full AS_PATH, NEXT_HOP, peering agreements, or application data permissions. A route leak can still carry a **Valid** state.

### 8.1. Three ROV States

| State | Meaning | Interpretation |
| --- | --- | --- |
| **Valid** | At least one covering ROA exists and permits the origin ASN and prefix length | Origin is authorized under current ROA data |
| **Invalid** | Covering ROA(s) exist, but none permits both the origin ASN and advertised length | Could be a hijack or **misconfigured ROA** |
| **NotFound** | No eligible ROA covers the evaluated route | No ROA origin evidence; **not inherently malicious** |

Some implementations use **NotFound**, **Unknown**, or equivalent labels for missing ROAs; verify exact terminology on the target platform.

**Never equate Invalid with "definitely an attacker."** Prefix holders can mis-specify maxLength, switch providers, or forget ROA updates. Even so, in a thoroughly tested and deployed architecture, **rejecting Invalid** is an essential ROV defensive control.

## 9. Examples of ROA, maxLength, and ROV Outcomes

Using two documentation ASNs **AS64496** and **AS64497**, alongside IPv4 **TEST-NET** prefixes reserved for examples. These entries exist **solely to illustrate matching logic**, not as usable public Internet routes or ROAs.

Suppose the lesson's RPKI validator holds one ROA:

~~~yaml
roaExample:
  prefix: 203.0.113.0/24
  authorizedOriginAsn: 64496
  maxLength: 24
  note: "Simulated lesson data; never create real ROAs for TEST-NET"
~~~

Evaluating BGP announcements:

| Advertised Prefix | Origin AS | Result | Explanation |
| --- | --- | --- | --- |
| 203.0.113.0/24 | AS64496 | **Valid** | Exact origin and length equals /24 |
| 203.0.113.0/24 | AS64497 | **Invalid** | Prefix covered by ROA, but ASN is unauthorized |
| 203.0.113.0/25 | AS64496 | **Invalid** | More-specific prefix exceeds maxLength /24 |
| 203.0.113.128/25 | AS64497 | **Invalid** | Wrong origin and exceeds maxLength |
| 198.51.100.0/24 | AS64496 | **NotFound** | Assumes no ROA covers this prefix |

**maxLength should not be set permissively by default to allow arbitrary more-specifics.** If a resource holder only intends to announce `/24`, avoid setting maxLength `/25` or `/32` for convenience. Widening maxLength allows more-specific announcements to evaluate as **Valid** under ROV, even if those announcements are unintended and still need other policies to catch them.

### 9.1. Two Origin ASNs for the Same Prefix

A prefix can legitimately originate from **multiple ASes** in multi-homing or specialized enterprise designs. When authorized, the resource holder may need **multiple ROAs** covering the genuinely used origin ASNs.

Never automatically treat **MOAS** as a hijack, nor permit multiple origin ASNs without business justification. Review contracts, routing plans, scheduled changes, and ROA authority.

### 9.2. A Different Prefix and Coverage Limits

A ROA for **203.0.113.0/24** cannot validate **198.51.100.0/24** because it does not cover the second range. **NotFound** does not mean "broken ROA" if a resource is unsigned; moving to Valid requires the resource holder to publish an appropriate ROA through proper channels.

## 10. Safe RPKI/ROV Deployment

A network deploying ROV must distinguish two responsibilities:

- **ROA publication:** the IP resource holder creates and manages origin authorizations for prefixes they hold.
- **ROV enforcement:** the receiving network's routers use validator-verified data to make decisions on peer BGP routes.

**ROAs must only be created by the party holding real authority over the resource.** An enterprise must never try to publish a ROA for an ISP's or partner's prefix just because traffic traverses them.

### 10.1. Prefix Holder Workflow

1. Inventory all announced prefixes, resource allocations, and current origin ASNs.
2. Verify multi-homing status and whether more-specifics are authorized and agreed upon.
3. Publish ROAs with the **minimum appropriate ASN and maxLength** from the authorized resource portal.
4. Confirm ROA publication appears and validators observe the expected state.
5. Monitor origin changes, related Invalid entries, and key/certificate lifecycles.
6. During ISP, ASN, traffic-engineering, or provider changes, update ROAs **before/after** the shift per schedule, accounting for validation propagation delay.

### 10.2. Route Receiver Workflow

1. Stand up trusted RPKI validator/cache instances; monitor freshness and availability.
2. Connect routers to validators via supported protocols (typically **RPKI-to-Router** or equivalent validated-payload delivery).
3. Start in **observe/monitor** mode: track Valid/Invalid/NotFound ratios without altering live routing.
4. Investigate Invalid routes overlapping critical business paths; coordinate with prefix holders to fix misconfigured ROAs.
5. Transition to **reject Invalid** under network policy and approved change control.
6. Test validator disconnect, stale-data handling, and rollback procedures for incidents.

**Never drop NotFound by default on the Internet**: many prefixes lacking ROAs are legitimate operational routes. Policies accepting NotFound while monitoring and enforcing other filters are evaluated separately from rejecting Invalid.

### 10.3. Validator Disconnects or Stale Data

Routers may retain synchronized data or change evaluation when caches expire, depending on implementation and policy. If an RPKI validator fails, **do not assume all routes instantly turn Invalid**. Inspect RTR/validator state, data timestamps, fail modes, and impact before acting.

Large deployments need **redundancy**, freshness alerts, and recovery runbooks. Relying on untrusted or stale RPKI data can cause decisions out of step with current ROA state.

## 11. AS_PATH Security, BGPsec, ASPA, and Route-Leak Prevention

### 11.1. ROV Does Not Validate the Entire AS_PATH

Suppose a route arrives with the right origin AS allowed by a ROA, yet traverses an AS sequence violating transit or peering policy. **ROV can still return Valid**. BGP security must add path-propagation controls, peer filtering, and route-leak detection.

### 11.2. BGPsec

**BGPsec** is an extension aimed at cryptographically verifying certain AS-path components within BGP UPDATEs under suitable deployment and interoperability conditions. This protection differs from origin-only ROV.

In practice, **BGPsec support and adoption are uneven**, and enabling BGPsec does not guarantee the entire data-forwarding path or all business policies are validated. Any network evaluating it must check device/peer compatibility and operational overhead rather than assuming BGPsec can simply be enabled everywhere.

### 11.3. ASPA

**Autonomous System Provider Authorization (ASPA)** uses signed authorization objects in the RPKI ecosystem to help verify AS provider relationships and detect certain anomalous propagation paths, depending on standardization and implementation support at deployment time.

ASPA targets **AS-path/route-leak** problems rather than ROV's origin focus. Never claim a network prevents all route leaks solely by using ASPA or assume universal router support. Always verify current standards and platform capabilities.

### 11.4. BGP Roles and OTC

Another leak-prevention aid is **BGP Roles** and the **Only-to-Customer (OTC)** attribute per relevant protocol rules. Peers can agree on customer/provider/peer roles; OTC rules are designed to help detect or block routes crossing unauthorized export boundaries.

BGP roles **must mirror real relationships and be configured consistently on both sides**. Misconfigured roles or one-sided deployment can alter behavior; never assume the feature is active merely because CLI syntax exists.

## 12. Protecting the BGP Session Itself

Even with sound import/export policies, BGP sessions need protection against unauthorized connections, session spoofing, peering disruption, and control-plane overload.

### 12.1. Peer ACLs and Connection Restrictions

- Allow only approved peer addresses to reach **TCP port 179** on appropriate interfaces or zones.
- Do not expose router management interfaces to untrusted networks without approved need.
- Apply anti-spoofing policies at suitable boundaries; protect routes to peer loopbacks when using multihop eBGP.
- Isolate the control plane into a management zone; log new sessions, dropped sessions, and rejected connection attempts.

An ACL allowing TCP 179 **does not authenticate the partner router**. Combine with session authentication where supported and device admin authentication.

### 12.2. TCP MD5 and TCP-AO

Some BGP deployments use the **TCP MD5 Signature Option** or **TCP Authentication Option (TCP-AO)** to help protect session TCP-segment authenticity and integrity per protocol mechanics.

| Mechanism | Meaning | Considerations |
| --- | --- | --- |
| **TCP MD5** | Shared-key authentication widely supported on BGP routers | MD5 carries cryptographic and operational limits; assess requirements and hardware support |
| **TCP-AO** | Newer TCP authentication with flexible key management and cryptography | Use only when **both peers** and gear truly support it and interoperability is tested |

These mechanisms protect **the TCP session between peers**, not the full multi-AS routing chain, and they **do not encrypt user data**. Shared keys must be kept secret, rotated, assigned owners, and changed synchronously on both sides; mismatched configs prevent peering from coming up.

### 12.3. GTSM / TTL Security

**Generalized TTL Security Mechanism (GTSM)** helps curb spoofed BGP packets arriving from distant sources by validating TTL/Hop Limit against topological assumptions.

For **direct eBGP**, systems can transmit high TTL/Hop Limit values (commonly 255) and validate received thresholds per rule. For **multihop** eBGP, never blindly apply single-hop TTL Security without adjusting for the actual path and platform support.

**GTSM is not cryptographic authentication**, cannot stop attacks from adjacent devices, and does not replace peer ACLs or key management.

### 12.4. Control Plane Policing (CoPP)

**CoPP** and router CPU controls rate-limit or prioritize traffic destined for the control plane by policy, reducing the risk of unwanted packets exhausting CPU or control resources.

Avoid overly aggressive policing that drops legitimate **KEEPALIVE, BFD, TCP 179, or management traffic** and resets sessions. CoPP also cannot replace upstream filtering when an ingress link is already saturated.

### 12.5. BFD and Availability

**Bidirectional Forwarding Detection (BFD)** enables rapid detection of forwarding-path loss to assist convergence, yet **BFD itself is not a BGP security feature**. When used, evaluate authentication support, CoPP interactions, and the impact of false-positive link failures on routing stability.

## 13. Example Topology: Dual-Homed Enterprise

Suppose an enterprise runs AS64496 and advertises a documentation prefix **203.0.113.0/24** inside an **isolated simulation lab**. It connects to **Provider A (AS64497)** and **Provider B (AS64498)**. All ASNs and IP prefixes are **documentation** values, not live Internet peering.

~~~mermaid
flowchart TB
    C["Enterprise AS64496<br/>Sample prefix 203.0.113.0/24"] -->|"eBGP, export per allowlist"| A["Provider A AS64497"]
    C -->|"eBGP, export per allowlist"| B["Provider B AS64498"]
    A --> X["External networks / other ASes"]
    B --> X
    A -. "Routes learned from A must not export to B without transit rights" .-> C
    B -. "Routes learned from B must not export to A without transit rights" .-> C
    C -. "Logs / RPKI / route events" .-> SOC["NOC / SOC monitoring"]
~~~

### 13.1. Required Policies

- **Inbound from ISP A/B:** accept agreed routes, check RPKI ROV if data is available, handle full table/default routes per hardware capacity and real policy.
- **Outbound to ISP A/B:** advertise only enterprise-authorized prefixes; never re-advertise routes learned from the other provider without transit rights.
- **BGP session:** connect only to approved peers, use session authentication where supported, and follow key-management procedures.
- **Availability:** monitor session state, latency, route counts, convergence, backup paths, and rollback plans.
- **Data plane:** firewalls and segmentation continue enforcing access paths across DMZ, application, data, and management zones regardless of which ISP is selected.

### 13.2. Route Policy Matrix

| Source | Destination | Subject | Expected Decision |
| --- | --- | --- | --- |
| Enterprise | ISP A | Own/authorized prefix | **Export** per allowlist |
| Enterprise | ISP B | Own/authorized prefix | **Export** per allowlist |
| Route learned from ISP A | ISP B | Provider-learned route | **Do not export** without transit rights |
| Route learned from ISP B | ISP A | Provider-learned route | **Do not export** without transit rights |
| Origin Invalid route | Edge router inbound | RPKI Invalid | Reject per approved ROV policy |
| Origin NotFound route | Edge router inbound | RPKI NotFound | Handle per policy; do not assume attack |
| Route exceeding prefix cap | Edge router | Over configured threshold | Alert and handle per platform behavior |

### 13.3. Vendor-Neutral Illustrative Policy

~~~yaml
bgpSecurityPolicy:
  environment: isolated-training-lab
  localAsn: 64496
  ownPrefixes:
    - "203.0.113.0/24"
  peers:
    - name: provider-a
      remoteAsn: 64497
      relationship: provider
      session:
        peerAcl: required
        tcpAuthentication: evaluate-both-ends
        gtsm: evaluate-topology
        controlPlaneProtection: required
      import:
        originValidation: monitor-then-reject-invalid
        prefixPolicy: approved-provider-routes
        maxPrefix: baseline-with-alert-and-rollback
      export:
        allow: own-authorized-prefixes-only
        deny: provider-and-peer-learned-transit-routes
    - name: provider-b
      remoteAsn: 64498
      relationship: provider
      session:
        peerAcl: required
        tcpAuthentication: evaluate-both-ends
        gtsm: evaluate-topology
        controlPlaneProtection: required
      import:
        originValidation: monitor-then-reject-invalid
        prefixPolicy: approved-provider-routes
        maxPrefix: baseline-with-alert-and-rollback
      export:
        allow: own-authorized-prefixes-only
        deny: provider-and-peer-learned-transit-routes
  rpki:
    owner: routing-operations
    localValidatorMonitoring: enabled
    invalidRouteHandling: change-controlled
    notFoundHandling: policy-defined
  operations:
    requirePeerOwner: true
    logAcceptedAndRejectedAnnouncements: true
    monitorPrefixOriginChanges: true
    recordConfigVersions: true
    rollbackTestedInLab: true
~~~

This YAML expresses **principles**, not device syntax ready to paste into a router. Placeholders like **baseline-with-alert-and-rollback** must be replaced with concrete measured thresholds; **monitor-then-reject-invalid** describes a phased rollout plan, not a rule simultaneously monitoring and rejecting.

## 14. BGP Security in Cloud, VPN, and Hybrid Environments

### 14.1. Cloud Connectivity Over BGP

Dedicated interconnects, private connectivity, or site-to-site VPNs frequently use BGP to exchange routes between enterprise and cloud networks.

A common risk is **advertising overly broad prefixes** or importing wrong routes across VPCs/VNets and datacenters, causing:

- Management networks gaining paths to unintended subnets.
- Traffic straying from test environments into production.
- Default routes unintentionally detouring through cloud or on-premises.
- Backup links breaking reachability or violating segmentation.

Cloud security groups and firewalls can still block policy-violating traffic, yet they **cannot fix every route deviation**. Manage route advertisements, acceptance, IAM permissions over config edits, and gateway logs together.

### 14.2. VPN

VPNs typically protect confidentiality and integrity **across the tunnel** when properly configured. Running BGP inside a VPN protects transport per tunnel mechanics, but **does not automatically authorize every advertised prefix**.

You must still apply **prefix filters, max-prefix, per-peer policies**, and relevant BGP controls. A BGP session coming up inside a tunnel never implies the peer may advertise routes to every internal VLAN or subnet.

### 14.3. MPLS and Partner Connections

MPLS networks or private carrier interconnects can link multiple sites. Across these networks, BGP route targets, import/export rules, and segmentation policies require strict product-specific governance.

**Private circuits do not equal inherently safe routes.** Advertisement mistakes at CE/PE or partner policy errors can surface routes in the wrong place; establish clear responsibility splits between enterprise and provider.

### 14.4. IPv6

Dual-stack enterprises must enforce controls across **both IPv4 and IPv6 BGP address families**. Prefix filters, ROAs, ROV, max-prefix, and monitoring must cover each address family appropriately.

Securing only IPv4 while neglecting IPv6 can leave unintended forwarding paths or announcements open—especially when services publish DNS AAAA records and clients prefer IPv6.

## 15. Monitoring BGP: Watching Both Control Plane and Service Experience

**A BGP session remaining Established does not prove routes are accurate.** Detecting route hijacks or leaks requires inspecting selected routes, origins, AS_PATHs, advertisement scope changes, and user impact.

| Metric Group | Examples to Observe | Meaning |
| --- | --- | --- |
| Session health | Peer Established/Idle, resets, uptime, notifications | Detects dropped sessions and transport/control-plane instability |
| Prefix counts | Received/advertised, accepted/rejected, max-prefix utilization | Warns of route leaks and table overflows |
| RPKI | Valid/Invalid/NotFound, validator freshness, RTR state | Flags mismatches or validation errors |
| Origin monitoring | Enterprise prefix origin ASN across vantage points | Detects announcements from unexpected ASNs |
| AS_PATH monitoring | Anomalous AS paths, propagation shifts, route leaks | Catches path deviations and export policy mistakes |
| Routing churn | UPDATE/withdrawal rate, best-path changes | Flags abnormal instability or flapping |
| Data plane | Loss/latency, controlled traceroute, reachability | Cross-checks real connectivity impact |
| Business services | DNS success, TLS handshake, API availability | Separates routing faults from application bugs |

### 15.1. Why Are External Vantage Points Necessary?

Internal routers only see routes sent by direct peers. To observe how enterprise prefixes appear to external ASes, use **route collectors, looking glasses, public BGP monitors, or external observation services** as appropriate.

Never conclude the entire Internet sees a bad route based on a single collector anomaly; different vantage points see different paths. Compare multiple sources and log exact measurement times.

### 15.2. Synthetic Sample Log

~~~json
{
  "timestamp": "2026-11-28T11:20:00+07:00",
  "event": "bgp_origin_change_candidate",
  "sensor": "training-route-collector",
  "prefix": "203.0.113.0/24",
  "expected_origin_asn": 64496,
  "observed_origin_asn": 64497,
  "rpki_state": "Invalid",
  "observed_at": "synthetic-external-vantage",
  "local_edge_action": "not-yet-verified",
  "classification": "investigate-origin-authority-and-change-window",
  "data_classification": "synthetic-training-event"
}
~~~

This event is strictly a **signal to investigate**, insufficient to conclude any AS acted maliciously. Verify prefix ownership, ROAs, contracts, and whether configuration changes were authorized. **Observed origin** reflects only that specific observer; corroborate across multiple sources.

### 15.3. Priority Alerts

- Organizational prefix suddenly seen with a **different origin ASN** without a change ticket.
- A peer sends route volumes above baseline or unexpected more-specific prefixes appear.
- Sudden spike in **RPKI Invalid** rates after ROA/peer edits.
- Export policy change causing provider/peer-learned routes to be exported to another partner.
- Rising BGP session resets, abnormal notifications, or router control plane nearing saturation.
- Service path shifts sharply alongside TLS/API availability drops.

## 16. Response Process for Suspected BGP Hijack or Route Leak

A strong **runbook** separates **detection**, **authority verification**, **impact containment**, **mitigation**, and **recovery**.

### Phase 1 – Evidence Collection

1. Record **prefix, expected ASN, observed origin, AS_PATH, timestamp, vantage point, and affected regions**.
2. Inspect BGP sessions, router config diffs, policies, RPKI state, and recent changes.
3. Cross-check IP resource records and ROAs with the authoritative holder.
4. Check for approved maintenance, ISP migrations, cloud route updates, traffic engineering, or planned MOAS.
5. Measure whether users/services experience outages or path diversion from multiple networks.

### Phase 2 – Initial Triage

| Initial Finding | Investigation Path |
| --- | --- |
| Unexpected origin and RPKI Invalid | Check announcement authority, misconfigured ROA, or hijack |
| Valid origin but abnormal AS_PATH/propagation | Check for route leak and export agreements |
| Frequent BGP session resets without prefix change | Check link, session auth, GTSM, CoPP, and hardware faults |
| Unexpected route to a cloud subnet | Check hybrid BGP, import/export, route tables, and peering |
| Only one collector shows shift, no impact | Continue checking vantage point and cache timing |

### Phase 3 – Coordinated Mitigation

Appropriate actions **once source is identified and approved**:

- Fix prefix filters or export policies on enterprise-controlled routers.
- Contact upstream/peer/NOC with evidence to investigate, filter, or withdraw the bad route.
- Fix truly misconfigured ROAs while accounting for RPKI propagation delay.
- Shift to planned backup paths and verify impact on critical services.
- Heighten monitoring and secure management channels if unauthorized edits are suspected.

**Do not counter by arbitrarily announcing a more-specific prefix onto the Internet.** It may be filtered by many networks, worsen instability, exceed announcement authority, and disrupt others.

### Phase 4 – Recovery Verification

1. Verify accepted/advertised routes per peer.
2. Check origin and AS_PATH across multiple external vantage points.
3. Confirm RPKI state and ROA/validator consistency.
4. Test reachability, DNS/TLS, and application services from multiple networks.
5. Document timeline, tickets, decisions, and lessons learned in the runbook.

**Never declare resolution just because one router sees the right route**: inspect external propagation and actual user outcomes.

## 17. Phased BGP Security Rollout

### Step 1 – Inventory Authority and Topology

List ASNs, public prefixes, resource rights, peers, customer/provider/peer relationships, BGP route reflectors, VPN/cloud links, and IPAM. Identify who holds permission to edit route policies, ROAs, peer sessions, prefix filters, and approval gates.

### Step 2 – Design Import/Export Policies

Create source/destination allowlists, filter invalid prefixes, evaluate AS_PATH, set max-prefix limits, and define full-table/default policies. Restrict exports by **actual role and transit rights**, never leaving allow-all policies in place.

### Step 3 – Protect Control-Plane Connections

Restrict sources reaching TCP 179, apply session auth where feasible, topology-appropriate GTSM, CoPP, and router RBAC. Coordinate key edits on **both peering ends** to prevent session drops.

### Step 4 – Deploy ROAs and ROV

Prefix holders prepare ROAs with proper maxLength. NOC deploys validators, observes Valid/Invalid/NotFound, fixes legitimate config-induced Invalids, and enforces Invalid rejection per plan. Set up cache monitoring and rollback paths.

### Step 5 – Test With Simulated Routes

Validate valid/invalid prefixes, wrong origins, more-specifics, route leaks, max-prefix breaches, and peer resets **in an isolated lab**. Never send fake announcements to the public Internet to "test."

### Step 6 – Monitored Production Rollout

Deploy by peer group with config backups, change windows, approvers, and impact monitoring. Watch both route counts and live connectivity—not only BGP Established.

### Step 7 – Periodic Review

Refresh prefix inventories, ROAs, peer contracts, router OS versions, export policies, key rotations, failover drills, external monitoring, and incident playbooks.

## 18. Safe Lab Test Matrix

**Labs must be isolated from production and live Internet routing.** ASNs 64496–64511 and TEST-NET ranges are used here to avoid colliding with real public resources. Tests only require **simulated route updates on lab routers** or authorized observation datasets; never announce documentation prefixes to the Internet.

| ID | Test Scenario | Expectation |
| --- | --- | --- |
| T-01 | Peer with right ASN sends allowlisted prefix | Accepted per import policy |
| T-02 | Customer peer sends out-of-scope prefix | Rejected with log or counter |
| T-03 | /24 route matching simulated ROA origin and maxLength | ROV returns Valid |
| T-04 | Same /24 with origin not allowed by ROA | ROV returns Invalid |
| T-05 | /25 exceeding maxLength /24 with valid origin | ROV returns Invalid |
| T-06 | Prefix covered by no ROA | ROV returns NotFound, handled per policy |
| T-07 | Router learns route from provider A, tries exporting to provider B | Export policy denies route leak |
| T-08 | Simulated peer exceeds configured max-prefix | Alerts/acts per platform behavior |
| T-09 | Session key changed on one side in lab | Verifies session reaction and recovery runbook |
| T-10 | RPKI validator disconnects in lab | Stale/fail policy behaves as designed |
| T-11 | Lab IPv6 prefix with dedicated ROV and filter | IPv6 policy behaves as expected |
| T-12 | Backup ISP path switch in simulation | Routes and reachability correct; no accidental transit export |

### 18.1. Evidence per Test Case

Each case should record:

1. Test ID, topology, config version, and timestamp.
2. Peer ASN, prefix, import/export direction, and peer relationship.
3. Simulated ROA, validator state, and expected ROV.
4. Route accepted/rejected, reason, and policy/rule ID if supported.
5. Best path, FIB/reachability, and behavior at simulated services.
6. Impact on other routes and verified rollback steps.

Never score a test successful solely because a `show BGP` command prints the prefix: a route can sit in the received table while filtered from best-path, or be selected while its next hop is unreachable.

## 19. Common Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Relying on TCP peer passwords alone to stop hijacks | Valid peers can still send wrong origins/prefixes | Import/export policy and RPKI ROV |
| Trusting all routes from private peers | Route leaks or bad announcements spread | Filter by relationship and prefix authority |
| Assuming ROV protects the entire AS_PATH | Origin-Valid route leaks can still happen | Policies, BGP Roles/OTC, or AS-path defenses |
| Blocking all NotFound routes | Drops valid routes lacking ROAs | Handle NotFound per policy and real data |
| Setting ROA maxLength too wide | Marks unintended more-specifics Valid | Scope narrowly and monitor |
| Wrong ROA during ASN/ISP changes | Valid routes become Invalid | Coordinate resource changes and ROV |
| Hard max-prefix without warning | Valid peers drop during table growth | Baseline, warnings, test behavior, and rollback |
| Missing export filters | Network turns into unintended transit/leaker | Relationship-based export allowlists |
| Checking only Established state | Misses path shifts or bad routes | Monitor prefixes, origins, paths, service metrics |
| Neglecting IPv6 testing | IPv6 paths remain weakly protected | ROV/filters/monitoring across both address families |
| Enabling GTSM without checking multihop eBGP | Unintentionally rejects BGP sessions | Verify topology and both-end settings |
| Exposed router admin credentials | Attackers alter BGP policies/ROAs | AAA/MFA, least privilege, audits, management isolation |
| Countering suspected hijacks with unauthorized more-specifics | Worsens instability, affects other networks | Coordinate with upstream, filter per authority |

## 20. Integrated Scenario: Route Leak After Cloud Interconnect Change

An enterprise connects to two ISPs and a BGP-enabled cloud gateway. After enabling a new policy to bring cloud app networks back to the datacenter, the SOC sees exported route counts to ISP B jump sharply alongside abnormal latency on certain paths.

**Hypothesis 1 – Route leak:** the enterprise router learned routes from ISP A or the cloud and exported them to ISP B outside agreement. Inspect export policies, communities, and advertised routes toward ISP B.

**Hypothesis 2 – Approved change:** the enterprise is authorized to provide transit or advertise extra prefixes per an approved plan. Look for change tickets, contracts, and service-owner confirmation; never assume malice by default.

**Hypothesis 3 – Route selection shift:** LOCAL_PREF, next hop, or route policy caused enterprise traffic to pick an unexpected path without leaking routes externally. Inspect best paths and reachability from multiple points.

**Hypothesis 4 – RPKI or prefix filtering:** certain routes scored Invalid or missed allowlists, shifting traffic onto backup links. Correlate ROV state, ROAs, and change windows.

### Verification Steps

1. Capture safe snapshots of routing tables and export/import policies on relevant peers.
2. Reconcile new prefixes, origins, AS_PATHs, and learned sources against route agreements.
3. Compare observations from both ISPs and external vantage points if available.
4. Isolate the bad routes and plan **exact policy fixes** instead of shutting down all of BGP.
5. Monitor connectivity to APIs, DBs, and cloud gateways; confirm firewalls/segmentation remain enforced.
6. Post-fix, confirm advertised routes return to authorized scope and service metrics recover.

**Conclusion:** ROV Origin Valid is a useful signal, yet insufficient to prove a route is leak-free. BGP security must begin with **announcement authority and export boundaries**, combined with detection, monitoring, and session controls.

## 21. Self-Check Questions and Exercises

### Question 1

How does BGP security differ from firewall packet filtering?

**Hint:** BGP policy governs routing paths and prefix announcements across routers/ASes; firewalls decide which traffic crosses a network boundary per policy.

### Question 2

How do route hijacks and route leaks differ? Why might RPKI ROV miss a route leak?

**Hint:** hijacks involve prefix origin/announcement authority; leaks involve out-of-policy route propagation. Origin can remain valid even when export paths are wrong.

### Question 3

Given ROA 203.0.113.0/24, AS64496, maxLength 24, what is the ROV outcome for route 203.0.113.0/25 origin AS64496?

**Hint:** Invalid, because /25 exceeds maxLength /24 in the covering ROA.

### Question 4

Should NotFound be treated as Invalid or blocked by default in every network?

**Hint:** No. NotFound means no covering ROA exists; many legitimate routes lack ROAs, requiring impact-assessed policies.

### Question 5

Why can the same prefix legitimately appear from multiple origin ASNs?

**Hint:** MOAS can be authorized in multi-homing or specialized designs; verify ownership and corresponding ROAs.

### Question 6

What aspects do TCP MD5/TCP-AO and GTSM protect? Do they authenticate the Internet AS_PATH chain?

**Hint:** they protect the peer TCP session or curb certain remote spoofed packets; they do not cryptographically sign the full AS path in standard BGP.

### Question 7

Why shouldn't a non-transit enterprise export routes learned from Provider A to Provider B?

**Hint:** it can turn the network into an unauthorized transit point, creating a route leak.

### Question 8

A BGP peer stays Established, yet users lose service access. What should you check?

**Hint:** accepted routes, best path, NEXT_HOP, ROV, route table/FIB, firewall rules, and reachability from multiple networks.

### Paper Design Exercise

Enterprise **AS64496** has two ISPs, one BGP cloud gateway, and needs to announce one **simulated** IPv4 prefix and one IPv6 prefix. Perform the following:

1. Draw the topology labeling provider/peer/customer relationships, trust zones, and management paths.
2. Build an import/export matrix per peer, specifying which routes may be sent to the other ISP.
3. Author a simulated ROA with proper maxLength and three BGP routes testing Valid, Invalid, and NotFound.
4. Describe one prefix hijack scenario and one route leak scenario along with needed logs and vantage points.
5. Propose TCP 179 session controls, control-plane protection, max-prefix, and RPKI validator failure behavior.
6. Draft a phased rollout plan and lab testing without announcing routes to the Internet.
7. Propose an incident runbook assigning owners, rollback steps, and service-layer impact checks.

**Passing criteria:** the route policy clearly states **who has authority to announce prefixes, which routes are imported/exported, how validation works, and how real user impact is measured**.

## 22. Key Takeaways

- **BGP security protects peering establishment and route exchange/advertisement**, not just one TCP session or IP address.
- **Prefix hijacks** involve announcement authority; **route leaks** involve out-of-policy propagation. The two risks require complementary controls.
- **Import/export allowlists, prefix/AS_PATH filtering, and max-prefix** form the bedrock of routing defense; design them around actual customer, peer, provider, and transit rights.
- **RPKI ROA/ROV validates origin AS** as Valid, Invalid, or NotFound; it **does not** authenticate the full AS_PATH or ensure the data plane isn't diverted.
- **Dropping Invalid must rely on trustworthy ROA/validator data and controlled rollout; NotFound is not inherently an attack.**
- **TCP authentication, GTSM, peer ACLs, CoPP, and router governance** harden the control plane, but do not replace route policy or ROV.
- **BGP Roles/OTC, BGPsec, and ASPA** add propagation defenses where supported, but should not be assumed universally deployed.
- **Always monitor origins/paths internally and externally, IPv4/IPv6, route counts, logs, and service reachability.** An Established BGP session alone never proves secure routing.
- **Isolated lab testing, change management, verification, and rollback** are mandatory because BGP mistakes carry broad blast radius.
