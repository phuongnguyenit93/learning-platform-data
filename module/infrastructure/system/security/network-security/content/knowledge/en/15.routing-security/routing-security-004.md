# Route Hijacking: Path Usurpation and Protecting Routing Integrity

**Route hijacking** occurs when an entity advertises or causes the routing system to accept a path **not authorized by the resource owner/operator**, diverting part of the traffic bound for the destination network onto the wrong path. On the Internet, a prominent example is **BGP prefix hijacking**: an Autonomous System (AS) issues BGP announcements for an IP prefix it has no right to originate, or manipulates origin/path details per routing mechanics. Inside internal networks, unauthorized route changes can also occur through dynamic routing protocols, static routes, default gateways, or network control infrastructure.

Consequences can include **loss of connectivity (blackholing/DoS)**, **diverting traffic through an unintended network**, **performance degradation**, or enabling traffic observation/tampering if additional conditions hold. **Not every route hijack can read encrypted data**: TLS/mTLS, server authentication, and application security layers retain vital roles.

This lesson belongs to the **Routing security** chapter of **SECURITY_NETWORK_SECURITY**, within the context of secure network architecture spanning segmentation, firewalls, VPNs, IDS/IPS, NAC/connection auth, DNS defense, wireless, and cloud. Learners combine routing-table analysis, control-plane monitoring, threat modeling, announcement authority governance, and incident response.

> **Example scope:** Addresses in 192.0.2.0/24, 198.51.100.0/24, and 203.0.113.0/24 are **TEST-NET** documentation blocks; 2001:db8::/32 is reserved for IPv6 examples; AS numbers 64510, 64520, 64530, and 64566 below serve lab modeling. Never originate routing announcements for these simulated prefixes onto the public Internet. Exercises rely on synthetic/offline route records and events.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Explain the difference between the **data plane** and **control plane**, destination networks/prefixes, next hops, ASes, and BGP paths.
2. Distinguish **prefix hijack**, **subprefix hijack**, **route leak**, **route misconfiguration**, and unauthorized internal route changes.
3. Analyze how **longest prefix match** lets a more-specific route alter traffic paths.
4. Understand **ROA, RPKI, Route Origin Validation (ROV)**, **Valid / Invalid / NotFound** states, and their limitations.
5. Design appropriate **prefix filtering, AS-path policies, BGP peer controls, IRR/RPKI, max-prefix, monitoring, and change management**.
6. Recognize alerts such as origin-AS changes, more-specific prefixes, path shifts, route withdrawals, and contextual route leaks.
7. Build verification and coordinated response playbooks without mistakenly blocking traffic from a single signal.
8. Practice reading route tables, analyzing RPKI with synthetic data, and building safe test matrices.

## 2. Routing Foundations: Why Can Paths Be Hijacked?

### 2.1. Routing Is a Decision, Not Proof of Identity

When a router needs to forward a packet to a destination address, it typically queries the **Forwarding Information Base (FIB)** populated from directly connected routes, static routes, and routing protocols. The FIB picks the matching route via **longest prefix match** and sends the packet out the corresponding interface/next hop. The **Routing Information Base (RIB)** stores candidate routes and selection outcomes per device policy/algorithm.

Two vital perspectives:

- **Control plane:** routers/ASes exchange, learn, select, and advertise route info; where route policies and session authentication operate.
- **Data plane:** IP packets actually move per the FIB; where firewalls, ACLs, NAT, QoS, and forwarding run.

If the control plane feeds false info into selection, the data plane can take the wrong path even as the router faithfully forwards packets per the FIB. **A firewall allowing TCP/443 does not verify that the BGP path to the destination IP is authorized by the owner.**

### 2.2. Prefixes and Longest Prefix Match

A CIDR prefix describes a block of addresses. Example:

~~~text
203.0.113.0/24 : covers 203.0.113.0 through 203.0.113.255
203.0.113.0/25 : covers 203.0.113.0 through 203.0.113.127

Destination address: 203.0.113.42
  Matches both /24 and /25
  => When both routes are installed in the FIB, the more-specific /25 is chosen.

Destination address: 203.0.113.200
  Outside the /25 above
  => Continues using another matching route, such as /24.
~~~

**Note:** BGP picks the best path among candidates for the *same NLRI/prefix* using BGP attributes and policies. Once routes are selected and installed, IP forwarding's **longest prefix match** favors the more-specific prefix when multiple prefixes cover an address. Never conflate BGP best-path selection with packet-forwarding prefix-length matching.

On the live Internet, many networks filter IPv4 prefixes longer than /24 or IPv6 prefixes longer than /48 under common policies, yet **there is no universal threshold guaranteeing every router filters identically**. A hijack's blast radius depends on filters, propagation, and per-network policies.

### 2.3. Autonomous Systems and BGP

An **Autonomous System (AS)** is a group of networks sharing a relatively unified routing policy, identified by an **ASN**. **BGP (Border Gateway Protocol)** exchanges reachability between ASes (eBGP) and can also operate within an AS (iBGP).

A BGP announcement for a prefix can carry:

| Field / Attribute | Role | What to Distinguish |
| --- | --- | --- |
| NLRI/prefix | Advertised destination network | Can be owner-allocated or unauthorized |
| AS_PATH | List of ASes recorded along the path per BGP semantics | Used for loop avoidance and policy; not a default end-to-end integrity certificate |
| Origin AS | Trailing AS on AS_PATH conventionally indicating route origin | Does not prove that ASN is authorized to announce the prefix |
| NEXT_HOP | BGP next hop for the route | Must be reachable via suitable IGP/static/connected routes |
| LOCAL_PREF | Preference for a route **within an AS** per policy | Set inside the AS; not a trusted Internet identity signal |
| MED | Hint for choosing an entry point into a peer AS under BGP rules | Comparison depends on policy/router; does not replace origin validation |
| Communities | Metadata controlling or tagging policy on supporting networks | Peer-sent communities need filtering, never arbitrary acceptance |

BGP was built to **exchange reachability** and operate on trust/policy relationships among networks. In standard BGP, a router receiving a route from a peer **does not automatically possess comprehensive cryptographic proof** that every AS_PATH segment or announcement is authorized. This is a key driver behind origin validation and filtering.

### 2.4. What Happens When Routes Change

~~~mermaid
flowchart LR
    U["User in AS64530"] --> ISP["Router / ISP"]
    ISP -->|"Valid route"| O["AS64510\nAuthorized origin"]
    O --> S["Service 203.0.113.42"]
    ISP -. "May switch path\nif accepting/preferring bad update" .-> H["AS64566\nUnauthorized origin"]
    H -. "Blackhole / diversion\ndepending on situation" .-> X["Unintended path"]
~~~

Dashed arrows represent risk scenarios—**not that every ISP will accept a bad route**. Individual networks may filter prefixes/ASNs, apply RPKI origin validation, or prefer another path per local policy. A single incident may impact **only part of the Internet**, not every network.

## 3. Forms of Route Hijacking and Easily Confused Incidents

| Scenario | What Happens | Risk / Distinction |
| --- | --- | --- |
| **Exact-prefix origin hijack** | An unauthorized AS announces the exact prefix a legitimate AS announces | Can attract traffic from networks accepting/preferring it |
| **More-specific / subprefix hijack** | An AS announces a more-specific subprefix, e.g., /25 under /24 | On networks accepting the subprefix, FIB favors it for covered IPs |
| **Route leak** | Route learned from one relationship (customer/peer/provider) is exported to another violating intended policy | Path may have valid origin yet pass through unwanted ASes; distinct from origin hijack |
| **Accidental misorigination** | Carrier/operator accidentally originates a route via config or typo in ASN/prefix | Impact can mirror a hijack despite lacking malicious intent |
| **Internal route manipulation** | Internal OSPF/IS-IS/BGP or static routes are added/modified without authorization | Internal diversion/blackhole, not necessarily involving global BGP |
| **Internal default-route hijacking** | Clients/routers adopt a gateway/default route advertised/configured by an untrusted actor | Can divert all egress traffic out of a network; watch DHCP/RA/IGP and access-layer hardening |
| **Authorized traffic engineering** | Network owner intentionally announces a more-specific or shifts policy per plan | Do not assume every origin/path shift is an attack; check owner and change ticket |

**Route leaks and hijacks can both cause outages**, yet their causes and controls differ somewhat. RPKI ROV catches certain **origin mismatches**, not full inter-AS import/export relationships, so a **route leak with an RPKI Valid origin** can still cause impact.

### 3.1. Exact-Prefix Hijack

In a valid setup, **AS64510** announces **203.0.113.0/24**. Another AS, say **AS64566**, announces the same prefix with a different origin. Networks receiving both pick paths using **local preference, AS_PATH, other BGP attributes, and local policy**, so only a subset of clients may follow the bad route.

Common signs include a **new origin ASN** for the same prefix, sudden path changes, sluggishness, or outages—yet **a single route record never proves announcer intent**.

### 3.2. More-Specific Prefix Hijack

If legitimate **203.0.113.0/24** exists and another network accepts an unauthorized **203.0.113.0/25**, traffic to **203.0.113.0–203.0.113.127** at that network follows /25 via longest prefix match, while the upper half continues following /24. This is why **monitoring exact prefixes alone is insufficient**.

On networks filtering IPv4 prefixes longer than /24, a /25 announcement may be rejected; that curbs impact but **never replaces filtering valid routes and watching subprefixes**. For IPv6, filter thresholds, announcement policies, and RPKI maxLength rules also require separate evaluation.

### 3.3. Traffic Diversion Does Not Mean Decrypted TLS

If a route hijack steers traffic to another endpoint, possible outcomes include:

- **Blackhole:** packets are dropped; clients time out.
- **Degradation:** path detours, high latency, or packet loss.
- **Interception/observation:** a network on the new path may see metadata and unencrypted packets.
- **Impersonation/alteration:** only possible if authentication/encryption or application layers have exploitable flaws; properly configured and verified modern HTTPS/TLS cannot be read by default.
- **Traffic redirection with forwarding:** traffic detours through an AS and still reaches the true destination, hard to spot from "app still works" checks alone.

Response policies must evaluate **observable impact** and active safeguards rather than claiming data exposure solely from an AS_PATH shift.

## 4. Route Hijacking on the Internet and Inside Enterprises

### 4.1. Inter-Organization BGP

On the Internet, one organization cannot directly control every intermediate router. It can govern:

1. Which prefixes/ASNs it is authorized to advertise.
2. What it exports to transit/peers and conditions on its own BGP sessions.
3. **ROAs in RPKI** when holding IP resource authority.
4. IRR route objects and prefix/AS policy lists sent to partners.
5. Route monitoring via collectors/looking glasses and alerting systems.
6. Contracts/coordination with upstreams, peers, and IP registries when bad routes appear.

You cannot directly order every network on the Internet to purge a BGP announcement; **recovery speed and completeness depend on filtering, propagation, and multi-party coordination**.

### 4.2. IGPs and Internal Routers

Inside an enterprise, analogous problems arise from **OSPF, IS-IS, static routes, DHCP default gateways, IPv6 Router Advertisements, VRF route leaking, internal BGP, or SDN control planes**. They are not always global BGP prefix hijacks.

Controls must be assessed per protocol:

| Surface | Defensive Control | Limitation |
| --- | --- | --- |
| OSPF/IS-IS adjacency | Protocol-supported neighbor auth, proper interfaces/passive-interface, control filtering | Neighbor auth alone does not block bad routes injected by a compromised authorized router |
| eBGP/iBGP session | Control-plane ACLs, TCP session auth when supported, GTSM/TTL-security where suitable, peer governance | Protects only the session/peer; does not verify every advertised prefix |
| Static/default route | RBAC/config auditing, change review, backups, and routing-table monitoring | Admin-added routes can still be wrong without review |
| LAN default gateway | DHCP snooping/RA Guard or L2/L3 device controls, NAC/802.1X, segmentation | IPv4/IPv6 mechanisms and device support vary |
| VRF/route redistribution | Import/export controls, tags/route policies, return-path testing | Route leakage across tenants/zones can open unintended paths |
| Cloud route table | IAM, IaC policies, route audits, network firewalls | Cloud route tables differ from Internet BGP, even though both alter next hops |

**Route controls and data controls must work together.** If a bad route sends Web-zone traffic toward the data zone, workload segmentation/firewalls can contain the damage; if zones run allow-all, a bad route expands reachable attack surface.

### 4.3. Route Hijack vs DNS Hijack, ARP Spoofing, and NAT

| Phenomenon | Affected Target | Primary Symptom |
| --- | --- | --- |
| Route hijacking | IP/prefix path or next hop | RIB/FIB, BGP updates/origin, routing table changes |
| DNS poisoning/hijack | **Domain → IP** mapping | DNS answers/resolvers differ from expected; IP route may still be intact |
| ARP spoofing / IPv6 ND abuse | Network-layer to link-layer address mapping on LAN | Neighbor/ARP table and L2 traffic mismatch |
| NAT misconfiguration | Address/port **translation** through a gateway | Pre/post-NAT mapping, rule hits, and return paths |
| Application redirect/proxy misconfig | HTTP endpoint called/forwarded | HTTP Host/Location, proxy route, TLS, and app logs |

Issues can occur simultaneously, yet **fixing DNS does not fix BGP** and vice versa. Start from raw facts: resolved name, true destination IP, selected route, and application response.

## 5. RPKI, ROA, and Route Origin Validation (ROV)

### 5.1. Why Is Certified Origin Data Needed?

A BGP route carries a prefix and origin AS, yet reading AS_PATH alone cannot prove **that AS is authorized by the IP holder to originate the prefix**. **Resource Public Key Infrastructure (RPKI)** provides Internet resource certification, enabling holders to publish and verify IP/ASN rights under RPKI rules.

A **Route Origin Authorization (ROA)** is a signed RPKI object specifying **which AS may originate** a prefix, plus the maximum allowed prefix length for that scope. Routers or controllers pull verified data from trusted validators/caches and perform **Route Origin Validation (ROV)** on BGP announcements.

~~~mermaid
flowchart LR
    H["IP resource holder"] -->|"Creates/maintains ROA"| PKI["RPKI publication"]
    PKI --> V["RPKI validator"]
    V -->|"Validated payloads\nRPKI-RTR"| R["BGP router applying ROV"]
    B["BGP peer sends route"] --> R
    R --> D{"Origin validation state"}
    D -->|"Valid"| A["Evaluate further via BGP policy"]
    D -->|"Invalid"| I["Drop / handle per policy"]
    D -->|"NotFound"| N["Separate policy\nnot Valid"]
~~~

**RPKI does not make a router automatically block all bad routes.** Dropping **Invalid** origins requires the router/platform to enforce the right **ROV policy** on inbound routes, with an active validator and fresh data. **NotFound** carries a distinct meaning from both **Valid** and **Invalid**.

### 5.2. Key Fields Inside a ROA

Suppose the prefix holder in this lesson manages **203.0.113.0/24** and authorizes **AS64510** to announce it:

~~~text
Simulated ROA:
  Prefix:     203.0.113.0/24
  Origin AS:  AS64510
  MaxLength:  24
~~~

| Field | Meaning | Security Note |
| --- | --- | --- |
| Prefix | Address range certified by the resource holder | Publish only for resources your organization controls |
| Origin AS | ASN authorized to originate covered announcements | Must include valid origin ASes per multihoming/partner design |
| MaxLength | Most specific prefix length permitted for the origin AS in this ROA | Overly wide MaxLength widens the space for unnecessary **Valid** subprefixes |
| Signature and certificate chain | Lets validators verify the object under RPKI | Expired ROAs, publication errors, or revoked certs can shift states |

With **MaxLength 24**, that ROA authorizes **AS64510** to originate **203.0.113.0/24**. An announcement of **203.0.113.0/25** is **not Valid under this ROA**, even from AS64510, because /25 exceeds MaxLength 24; absent another matching ROA, it becomes **Invalid**.

**Recommendation:** set MaxLength equal to the actual prefix length needed wherever possible; widen to subprefixes only with clear need and an announcement plan. If AS64510 intentionally announces subprefixes, ROAs must match that origin/length list.

### 5.3. The Three Origin Validation States

Under the ROA model above, routes evaluate as follows:

| BGP Announcement Under Review | Covering ROA | Theoretical ROV Result | Reason |
| --- | --- | --- | --- |
| 203.0.113.0/24, origin AS64510 | 203.0.113.0/24, AS64510, max24 | **Valid** | Matches origin and length |
| 203.0.113.0/24, origin AS64566 | Same ROA | **Invalid** | Origin AS differs from authorized AS |
| 203.0.113.0/25, origin AS64510 | Covered by /24 max24 ROA | **Invalid** | Subprefix exceeds permitted length |
| 203.0.113.0/25, origin AS64566 | Covered by /24 max24 ROA | **Invalid** | Both origin and maxLength fail |
| 198.51.100.0/24, origin AS64520 | Assumes **no covering ROA** | **NotFound** | No ROA data to judge origin validity |
| 203.0.113.0/24, origin AS64510, abnormal AS_PATH | Same ROA | **Valid** on origin | ROV does not verify the full AS_PATH |

Real states depend on the **entire set of valid ROAs at check time**, not one table row. A prefix can be covered by multiple ROAs; an announcement is **Valid if at least one ROA matches prefix/length and origin**, **Invalid** when covering ROAs exist but none matches, and **NotFound** when no covering ROA exists per origin-check rules.

**Never treat NotFound as verified success.** It denotes an absence of origin certification in RPKI, requiring IRR, resource authority, contract, and monitoring checks.

### 5.4. What ROV Does and Does Not Protect Against

ROV helps when a network receives a route whose **origin ASN mismatches existing ROAs**, including many exact-prefix or more-specific origin hijacks. However:

- **ROV checks only prefix/ASN origin**, not every AS along AS_PATH.
- A **route leak with a valid origin AS** can still evaluate as **RPKI Valid**.
- An adversary advertising a path with the **right origin AS** while forging earlier path segments is not caught by origin-only ROV.
- Networks not deploying ROV can still accept **Invalid** routes; effectiveness scales with enforcement coverage.
- **Bad ROAs from resource holders** can inadvertently mark valid routes Invalid and break reachability across ROV-enforcing networks.
- **Validator/cache faults, stale data, or router–cache link errors** need monitoring; behavior without validation data depends on system policy.
- **ROV does not replace prefix filtering, BGP relationships, route-leak prevention, TLS, monitoring, or incident plans.**

Beyond RPKI, mechanisms protecting AS paths and inter-AS relationships are evolving with varying adoption; always verify router, software, peer compatibility, and operational status rather than assuming one technology stops all hijacks.

### 5.5. Legitimate Cases to Review Before Publishing ROAs

Before creating or editing production ROAs, inventory:

1. **Current origin ASNs** of every IPv4/IPv6 prefix.
2. **Multihoming:** multiple ISPs often share **one origin AS**; transit ASes normally do not become origins merely for carrying traffic. If truly using multiple origin ASNs, publish matching ROAs.
3. **DDoS mitigation/scrubbing:** providers may announce prefixes or alternate origins during incidents; confirm the model against contracts before editing ROAs.
4. **Traffic engineering:** are subprefixes announced under approved conditions? Do MaxLength and filters match?
5. **ASN migrations/mergers:** transition windows may intentionally hold multiple valid origin ASNs.
6. **IPv6:** ROAs and prefix lengths must be planned separately from IPv4.
7. **Cloud/bring-your-own-IP changes:** onboarding and origination may carry provider-specific conditions.

Never set "widest possible maxLength" just to silence alerts. Every expansion needs an **owner, justification, and test**, as it enlarges the accepted announcement surface.

## 6. BGP Control Layers Around Route Hijacking

### 6.1. Edge Prefix Filtering

**Ingress filtering** on a BGP peer decides **which routes are accepted from that peer**. **Egress filtering** decides **which prefixes may be advertised to that peer**. Together they enforce business relationships and announcement rights instead of trusting every BGP update.

| Policy | Example Intent | Benefit |
| --- | --- | --- |
| Customer prefix allowlist | Accept only registered/approved prefixes from that customer | Reduces customer mis-announcements or overreach |
| Origin-AS checks and ROV | Drop/tag Invalid per policy; validate against authoritative sources | Mitigates a portion of origin hijacks |
| IRR-based filtering | Build/review prefix/AS lists from verified route objects | Supports customer relationship ops; verify data accuracy/freshness |
| Export policy | Announce only own or relationship-permitted routes | Prevents bad outbound announcements, reduces route leaks |
| Prefix length policy | Bound specificity separately for v4/v6 | Reduces anomalous routes and enforces operational norms |
| Default-route policy | Accept or originate default routes only when authorized | Prevents unintended mass path shifts |
| Max-prefix / prefix limits | Detect/cap excessive prefixes sent by a peer | Limits blast radius of leaks or mass update faults |
| Community controls | Accept only agreed-upon meaningful communities | Stops peers from triggering unintended local-pref/blackhole actions |
| Peer/session security | Establish BGP connections only with authorized neighbors | Reduces unauthorized or spoofed routing sessions |

**A proper prefix filter comes from authorized prefix/ASN records**, never copied blindly from live observed tables, which might already hold unwanted routes.

### 6.2. Protecting Announcement Authority and BGP Relationships

An ISP typically holds customer, peer, and transit provider relationships, each carrying distinct **export/import policies**; route leaks often occur when routes learned from one relationship are forwarded into an unsuitable one.

Conceptual example:

~~~text
Enterprise AS receives a default route from transit.
Enterprise AS is authorized to announce prefixes it owns/manages.

WRONG:
  Export all routes learned from provider A to provider B
  despite having no intent to provide transit between them.

INTENDED:
  Export to provider B only authorized prefixes
  and additional routes explicitly approved by contract/policy.
~~~

This is **policy thinking**, not BGP commands. Multihoming, IX/route servers, transit networks, or specialty services have varying requirements. Designs must distinguish **customer cones, relationship-valid paths, and traffic engineering needs**; never force one rule across every network.

### 6.3. Session Authentication and Control-Plane Controls

Supported BGP TCP session auth, control-plane ACLs, **GTSM/TTL-security** in suitable peer models, connection-source bounds, and session governance curb spoofing or abuse targeting routers. They **do not certify origin for every prefix**: an authenticated peer can still transmit bad routes if misconfigured or compromised.

Protect:

- **Router admin privileges** via AAA, RBAC, MFA/jump hosts per architecture.
- **SSH/API/telemetry** on management networks, avoiding unnecessary Internet exposure.
- **BGP neighbor configurations** including ASN, peer IP, session type, route policies, and limits.
- **Change control**, config versioning, drift checks, and backups/rollback.
- **Update-processing capacity:** platform-appropriate CoPP, resource caps, and alerts on CPU/memory/route churn.

### 6.4. Incremental Route Origin Validation Rollout

Defensive rollout on networks controlling BGP routers:

1. Inventory routers, OS versions, RPKI validator/RTR capability, and v4/v6 BGP flows.
2. Architect at least one **trusted** validator/cache source with availability and data checks.
3. Enable **RPKI state** observation and compare against live route tables before filtering.
4. Investigate **Invalid** routes belonging to your enterprise/customers: could be stale ROAs, AS shifts, or unrecorded valid traffic engineering.
5. Design an ROV policy **rejecting Invalid** aligned with security goals, platform support, and cache/validator outage handling.
6. Deploy across scoped peers, monitoring reachability, Valid/Invalid/NotFound counts, and live traffic effects.
7. Review via route collectors and failover tests, then expand once criteria pass.

**Distinguish Invalid due to bad ROA** from **Invalid due to unauthorized announcement** before changing org-wide rules. Dropping a valid prefix due to a faulty ROA can sever services across ROV-enforcing networks.

## 7. Detecting and Monitoring Route Hijacking

### 7.1. Data to Collect

A monitoring program needs multiple vantage points:

| Source | Data | Value | Limitation |
| --- | --- | --- | --- |
| Own BGP routers | Adj-RIB-In/Loc-RIB, best path, peer, updates, withdrawals per capability | Shows exactly what you receive and select | Does not reflect the entire Internet's choices |
| RPKI validator/ROV logs | Valid/Invalid/NotFound, refresh timestamps, cache state | Catches origin-validation shifts and data faults | Does not verify the whole AS path |
| Public route collectors / looking glass | Prefix, origin AS, paths across vantage points | Shows external propagation and origin shifts | Incomplete view, delays, differing policies |
| IRR/route registries & resource ownership | Prefix–ASN matching and registration changes | Adds operational context | Data can be stale or inaccurate |
| Flow/NetFlow/IPFIX/sFlow | Path shifts, load, observed next hops/ports per source | Hints at impact on real traffic | Metadata only; sampling and placement bias |
| Authorized active probes | Ping/traceroute/TCP/TLS checks from multiple regions | Gauges availability, RTT, hop/path changes | Traceroute may not match full BGP path |
| DNS/application telemetry | IP resolution, TLS connects, app errors | Separates routing faults from DNS/app bugs | Standalone data lacks Internet origin AS visibility |
| Control-plane/IAM audit | Edits to neighbors, prefix filters, ROAs, cloud routes | Verifies who made changes and approvals | Missing logs do not prove no change occurred |

**Never infer an origin hijack from traceroute alone.** Hops can be hidden, use MPLS/ECMP, rate-limit ICMP, or follow asymmetric return paths. Route collectors and ROV provide far stronger control-plane signals for evaluating prefix announcements.

### 7.2. Warning Signs

- **Unexpected origin ASN:** a managed prefix shows an origin outside the approved list.
- **Unexpected more-specific:** an unplanned subprefix appears.
- **RPKI Invalid:** announcement violates covering ROAs at evaluation time.
- **Origin/path changes:** AS_PATH or next hop shifts unusually; may still be valid traffic engineering.
- **Route withdrawals/route churn:** a prefix repeatedly drops and re-announces.
- **Reachability degradation:** rising timeouts, RTT, or packet loss across regions right after a route update.
- **Unexpected route exports:** provider/peer routes sent to improper neighbors.
- **Changes to ROA/IRR/BGP policy:** unplanned modifications to resources or routing.
- **Blackhole/traffic drop indicators:** destination unreachable from some regions; distinguish from approved DDoS mitigation.

Alerts should prioritize **prefixes serving critical assets** with clear owners, while covering supporting infrastructure like DNS resolvers, identity providers, API gateways, VPN gateways, and cloud control systems.

### 7.3. Monitoring Event Structure

Example **synthetic JSON**, not a fixed router or SIEM schema:

~~~json
{
  "event_id": "bgp-observer-20261128-001",
  "event_time": "2026-11-28T03:15:00Z",
  "observer": {"id": "route-collector-lab-1", "asn": 64530},
  "address_family": "ipv4",
  "prefix": "203.0.113.0/24",
  "origin_asn": 64566,
  "as_path": [64520, 64566],
  "rpki_state": "Invalid",
  "approved_origin_asns": [64510],
  "event_kind": "unexpected_origin",
  "action_taken": "alert_only",
  "source": "synthetic_lab_data"
}
~~~

When normalizing events, retain:

| Field | Rationale |
| --- | --- |
| event_time and ingest_time | Handles delay/clock skew; aligns with config changes |
| observer/peer/ASN | Identifies vantage point and BGP relationship |
| AFI/SAFI, prefix, origin ASN | Separates IPv4/IPv6 and route type; identifies subprefixes |
| AS_PATH and needed attributes | Aids path and route-selection investigation |
| RPKI validation state + data timestamp | Matches against ROAs and validator state at that moment |
| Approved origin registry + version | Compares against controlled approved lists |
| Update/withdraw, first_seen/last_seen | Shows announcement lifecycle and duration |
| BGP policy result / action | Separates detection-only from actually filtered routes |
| Asset/service/criticality/owner | Drives incident priority and escalation contacts |
| Raw source + correlation/case ID | Traceability and audit |

Never log **"route blocked"** if the record is only an alert from a monitoring system. An observer can still see an announcement even if your own router filtered it; ROV enforcement must be checked at the enforcement point.

### 7.4. Multi-Source SIEM Correlation

A higher-value use case than raw BGP alerts:

~~~text
IF origin ASN of a critical prefix is not in allowlist
AND (RPKI state is Invalid
     OR an unplanned subprefix appears)
AND shift is seen from >= 2 independent vantage points
THEN create an investigation case
     attaching ROA snapshot, BGP paths, route owner, and change calendar

IF availability probes degrade concurrently
THEN escalate priority based on measured impact

DO NOT auto-block an ASN or withdraw routes from the Internet solely from this case.
~~~

The **2 vantage points** condition here is only an **option to raise confidence**, not a mandatory rule. A regional hijack impacting one region can still be severe; never write rules that drop single-vantage alerts.

### 7.5. Active Probing Across Multiple Regions

If an organization runs an API in AS64510, tests should cover:

1. **Control plane:** current prefix and origin ASN at route collectors, own routers, and accessible ISP tools.
2. **Data plane:** authorized TCP/TLS/API availability checks from key customer regions.
3. **Name resolution:** confirm DNS returns expected IPs to avoid confusing route hijacks with bad DNS records.
4. **RPKI health:** ROAs, expiry/trust chains, and validators/caches across both IPv4 and IPv6.
5. **Change correlation:** were ISP, ASN, cloud, mitigation, RPKI, or route-policy changes approved?

An HTTP 200 probe **does not prove there is no traffic diversion**. Depending on the case, an unintended route may still forward packets onward to the real service. Conversely, HTTP 500 does not prove a hijack, as the app may have an internal fault.

## 8. Threat Modeling Route Hijacking

| Asset / Entry Point | Threat | Consequence | Control / Evidence |
| --- | --- | --- | --- |
| Org public IPv4/IPv6 prefixes | Unauthorized origin ASN advertises prefix | Traffic diversion, blackhole, outage | Accurate ROAs, peer ROV, prefix filtering, route collectors |
| BGP session with upstream | Peer sends wrong or excessive routes | Route leak, corrupted table, ops impact | Import/export policy, max-prefix, control-plane protection |
| Router control plane | Admin credentials leaked or unauthorized edits | Origin/policy/next-hop edits, route withdrawals | AAA/RBAC, audit, backups, change review, mgmt isolation |
| DDoS mitigation provider | Incident announcement model left outdated | Valid routes turn RPKI Invalid, breaking mitigation | Contracted ROA/allowlists, drills, and pre-coordination |
| Route registry/ROA | Erroneous edits or overly broad rights | ROV networks drop valid routes, or permit unneeded origins | Resource/IPAM governance, approvals, periodic audits |
| Data-center IGP | Unauthorized neighbor/route injection | Bad next hops, zone isolation, internal blackholes | Neighbor auth, control-plane segmentation, policy, monitoring |
| Cloud route table/VPN | Workload routes shifted to another middlebox | Control bypass, broken return paths, traffic exposure | Cloud IAM/audit, network firewalls, reachability/return tests |
| End-user application | Traffic hits wrong or blocked endpoint | TLS errors, outages, or session risks on weak validation | Proper TLS/mTLS, identity/authz, telemetry, failover |
| Monitoring pipeline | Single vantage point, stale RPKI/log data | Missed detection or false positives | Multi-vantage, data quality, clock sync, health alerts |

### 8.1. STRIDE for Routing

- **Spoofing:** impersonating a route origin or spoofing a peer when the control plane lacks protection.
- **Tampering:** unauthorized additions/edits to prefixes, AS_PATH, next hops, route policies, or announcement permissions.
- **Repudiation:** missing audit logs and config versioning to trace who altered routes/ROAs.
- **Information disclosure:** traffic traversing unintended networks exposes metadata and unencrypted traffic; does not break properly configured TLS by default.
- **Denial of Service:** withdrawing routes, blackholing, inducing route churn, or overloading congested paths.
- **Elevation of privilege:** accounts able to alter BGP/ROA/cloud routes beyond organizational bounds gain control over network paths.

### 8.2. Conceptual Attack Tree

~~~mermaid
flowchart TD
    G["Goal: divert traffic for a prefix onto the wrong path"] --> A{"Affected surface"}
    A --> B["Internet BGP"]
    A --> C["Internal IGP / static"]
    A --> D["Cloud / VPN route policy"]
    B --> E["Unauthorized origin"]
    B --> F["Route leak / export policy error"]
    C --> H["Unauthorized neighbor/route config"]
    D --> I["IAM or route table modified"]
    E --> R["RPKI ROA + ROV + prefix filter"]
    F --> S["Import/export policy + AS-path monitoring"]
    H --> T["Control-plane protection + audit"]
    I --> U["Cloud IAM + change control + flow tests"]
~~~

This diagram serves to **identify protection and verification layers**, not an attack execution sequence. Each branch carries distinct preconditions and trust boundaries tied to the concrete network design.

## 9. Response Process for Suspected Route Hijacking

A routing incident can evolve rapidly, impact regions unevenly, and require coordination with **ISPs/transit, cloud, DDoS mitigation providers, IP resource managers, and application teams**. Never hastily alter routes or ROAs based on one dashboard alone.

### 9.1. Step 1 — Verify the Signal and Scope

Upon receiving an alert:

1. **Identify the prefix:** log IP family, prefix, expected origin AS, owner, and criticality.
2. **Record observations:** abnormal origin AS, more-specific prefix, suspected route leak, unusual AS_PATH, withdrawal, or reachability loss?
3. **Corroborate independently:** at least one other observer if available, local BGP router logs, and validator/ROV data.
4. **Verify timing:** UTC event time, detection time, recent route policy or ROA edits.
5. **Check authorized changes:** ASN migrations, maintenance, multihoming, CDN/anycast, DDoS mitigation, or carrier-approved updates.
6. **Determine real impact:** affected regions, TCP/TLS errors, RTT, packet loss, traffic drops, and app metrics.

For **more-specific prefixes**, verify whether observing networks actually accepted the subprefix and which services sit inside it; do not assume every address in the parent prefix is diverted.

### 9.2. Step 2 — Classify the Source and Fault Layer

| Symptom | Hypothesis to Test | Useful Evidence |
| --- | --- | --- |
| Origin not on allowlist, RPKI Invalid | Unauthorized origin announcement or ROA/registry error | ROA snapshot, route collectors, customer/partner AS changes |
| Valid origin, path crosses odd AS | Traffic engineering, route leak, or BGP relationship shift | Multi-vantage AS_PATH, import/export policy, provider contracts |
| Subprefix appears suddenly | Subprefix hijack or valid traffic-engineering announcement | Approved prefix inventory, maxLength, route filters |
| Prefix withdrawn across regions at once | Upstream outage, router fault, policy/ROA error, or DoS | BGP withdrawals, device health, ROA edits, ISP status |
| Only one ISP sees odd route | Local propagation issue, ISP filter, or policy | ISP looking glass, peer routes, multi-region paths |
| DNS flips IP while BGP origin unchanged | Likely DNS/app issue rather than route hijack | Authoritative DNS edits, resolver logs, route path to new IP |
| IP/TLS intact, latency rises | Path detour, congestion, traffic engineering, or DDoS | Flow metrics, multi-region probes, AS-path timeline |
| Cloud route table changed, Internet BGP normal | Cloud internal routing error/attack | Cloud IAM audit, route history, firewall and VPC flow logs |

An **Origin Invalid** carries high investigation priority yet **does not prove hostile intent**. Contact the prefix holder and announcing parties—especially around ROA edits or DDoS provider shifts.

### 9.3. Step 3 — Preserve Evidence and Avoid Extra Disruption

Open a case containing:

- BGP update/withdraw records, prefix, AS_PATH, RPKI state, and timestamped ROA lists.
- Vantage points/collectors, peer details, and differences across observing networks.
- Pre- and post-change prefix filters, ROV policies, and ROA/IRR objects if applicable.
- Route tables/RIB/FIB at authorized observation points; BGP session states.
- Legitimately collected synthetic app checks, TLS, DNS, RTT, and network flows.
- UTC timeline, change tickets, admins/ISP contacts, decisions, and actions taken.

Never paste router secrets, private keys, or customer data into public tickets. When reporting to ISPs or operator communities, share only fields needed to locate the route, timestamp, and announcing source per procedure.

### 9.4. Step 4 — Authorized Coordinated Mitigation

Depending on evidence, operations may:

1. **Contact upstreams/peers or the network issuing the anomalous announcement** with prefix, ASN, timestamps, and route evidence; request checks, filtering, or withdrawal per their responsibility.
2. **Verify your own ROAs and IRR records**; fix misconfigurations **only when authorized and substantiated**, without blindly opening MaxLength/ASNs as a quick fix.
3. **Ensure valid routes are exported** and local import/export filters are sound; stop self-inflicted leaks if present.
4. **Enforce/adjust filtering on controlled edges** per approved policy; ensure vital legitimate prefixes/paths are not blocked.
5. **Coordinate with DDoS mitigation/CDN/ISP** on backup path shifts when appropriate, keeping ROA data and announcement rights aligned.
6. **Protect applications:** maintain TLS/mTLS verification and monitor sessions, sensitive data, and exposed services.
7. **Notify internal stakeholders** by tier: SOC, NOC, app owners, incident managers, and customers/partners as required.

**There is no universal "change one route to fix the whole Internet" button.** Production BGP changes carry broad blast radius and must be executed by authorized network admins following procedure. This lesson never asks you to issue or send real BGP announcements.

### 9.5. Step 5 — Verify Recovery and Residual Risk

~~~mermaid
flowchart TD
    A["Alert: abnormal origin / path"] --> B["Verify prefix, AS, time, multiple views"]
    B --> C{"Approved valid change?"}
    C -- "Yes" --> C1["Check ROA/policy, update inventory and test"]
    C -- "No or unclear" --> D["Separate origin hijack / leak / internal route"]
    D --> E["Assess reachability and app impact"]
    E --> F["Coordinate ISP, resource owner, NOC/SOC"]
    F --> G["Approved mitigation, preserve evidence"]
    G --> H{"BGP path, ROV, app probes stable?"}
    H -- "No" --> F
    H -- "Yes" --> I["Monitor stability, residual risk, postmortem"]
    C1 --> I
~~~

Recovery criteria go beyond seeing the bad route vanish from one collector. Verify:

- **Origin AS/prefix** and paths across multiple vantage points align with design.
- **ROV/ROA** shows no residual Invalid state dropping valid routes.
- **Service traffic** returns to acceptable levels in affected regions.
- **No unexplained subprefixes or route leaks** persist.
- **Encrypted connections, auth, and apps** operate cleanly with no signs of post-incident abuse.
- **Response actions are reversible** or formally recorded as approved operational configs.

### 9.6. Post-Incident: Postmortem

Document root cause when evidenced (config, policy, resource rights, or unauthorized action), impact by time/region, visibility blind spots, ROA/IRR/filter quality, and approved follow-up changes. If cause remains unproven, record **"undetermined"** rather than blaming carriers or individuals without data.

Preventive follow-ups typically include tightening export/import policies, publishing accurate ROAs, upgrading ROV or monitoring, improving IPAM/route inventory, testing failover, and refreshing upstream escalation contacts.

## 10. Integrating Routing Security with Network Defense Layers

### 10.1. Firewalls, ACLs, Segmentation, and Routing

**Routing decides paths**, while **firewalls/ACLs enforce traffic permissions at enforcement points**. Route hijacking can send traffic along another path **bypassing intended firewalls** if the architecture allows alternate paths. Therefore:

- Place controls at real enforcement points for every trust boundary—never assume all packets cross a single perimeter firewall.
- For segmentation, enforce east–west controls at hosts, workloads, or appropriate gateways; a bad internal route should not grant DB access.
- Monitor **route tables and security policies** together whenever a zone gains unexpected reachability.
- Ensure return paths do not bypass stateful firewalls/NAT and break valid sessions.
- Enforce default-deny at control points, without treating default-deny as a substitute for protecting the control plane.

### 10.2. VPN, BGP Over Tunnels, and Hybrid Cloud

Site-to-site VPNs or private links carry app traffic and may run BGP to exchange private routes. A bad BGP update across a tunnel can disrupt **internal paths** even when the public Internet is stable.

For example, in a cloud–on-prem setup with two redundant VPN tunnels, importing an unintended "0.0.0.0/0" route can pull heavy traffic down the wrong tunnel. Ensure you:

- Bound **prefix import/export**, default routes, peer ASNs, and route metrics per design.
- Authenticate and protect VPNs, BGP sessions, route policies, and permissions to edit cloud route tables.
- Check overlapping IPs/VRFs and NAT policies across merged environments.
- Drill **failover** so return paths do not skip expected firewalls/NAT.
- Monitor tunnel health, BGP sessions, route changes, latency, and app probes.

**RPKI ROV primarily validates public prefix origin rights against ROAs; it cannot simply be applied directly to verify RFC1918 routes inside enterprise VPNs.** For private routes, explicit import/export control and peer identity remain central.

### 10.3. DNS, WAF, TLS, and Application Identity

When apps report hostname unreachable, separate investigation steps:

~~~text
Which IP address does DNS return?
  ↓
Is the IP route to that address accurate?
  ↓
Do firewalls/ACLs/NAT along the real path permit traffic?
  ↓
Does TLS/mTLS verify hostname, certificate, and peer?
  ↓
Do WAF/reverse proxy/API accept the request and app permissions?
~~~

During a diverting route hijack, **properly configured TLS** helps clients reject mismatched peers, curbing impersonation. Yet it cannot guarantee **availability**: a blackhole still causes request timeouts.

**Private DNS zones** do not validate Internet routes; **DNSSEC** protects DNS integrity given valid trust chains, not BGP AS_PATHs. **WAF** inspects HTTP requests along traversed paths without validating origin ASNs. Each layer owns a distinct job.

### 10.4. IDS/IPS, SIEM, and Route Monitoring

IDS/IPS inspects packets or metadata on the wire; SIEM can correlate **BGP/ROV alerts, DNS, firewalls, flow logs, VPNs, WAF, cloud audits, and application telemetry**:

| Signal Sequence | Cautious Interpretation |
| --- | --- |
| BGP origin shift + RPKI Invalid + multiple probe timeouts | Potential routing incident impacting reachability; check ROAs and change records |
| BGP origin unchanged + AS_PATH shift + rising latency | Possible route leak/traffic engineering/detour; not necessarily origin hijack |
| Cloud route table edited + VM egress hits odd appliance | Check IAM, approved changes, and actual network path |
| DNS record IP changes + app hits TLS errors | Could be DNS or endpoint/proxy fault; check BGP separately if suspicious |
| IPS sees packets on one path, BGP collector shows another | Sensor placement/traffic asymmetry, collector vantage, and VPN paths may explain the gap |
| RPKI validator drops + Invalid count plunges | **Likely loss of validation data**, not necessarily fewer hijacks |

When ingesting routing events into SIEM, enforce **trusted data sources**, clock sync, correlation IDs/route keys, asset-scoped RBAC, and ingest health alerts. Never auto-invoke APIs to alter routes or block an AS based purely on externally modifiable feeds.

### 10.5. Wireless and User Networks

On user Wi-Fi/ethernet, route control can be disrupted by **wrong DHCP gateways, unwanted IPv6 Router Advertisements, rogue route-advertising devices, or VPN split tunneling**. While distinct from global BGP hijacks, they share the outcome: "clients pick an unintended path."

Controls such as **NAC/802.1X, DHCP snooping, RA Guard, port security, guest segmentation, MDM, and VPN policies** help depending on infrastructure capabilities. Monitoring default gateways, DNS resolvers, and real client reachability complements ISP BGP monitoring.

## 11. Prefix/ASN Lifecycle Governance and Configuration Control

### 11.1. Building an Authorized Route Intent Registry

An internal **routing intent** table lets you compare external Internet signals against approved state:

| Field | Meaning | Lab Example |
| --- | --- | --- |
| Address family / prefix | Address block to protect | IPv4 203.0.113.0/24 |
| Owner / service | Responsible party and service | NOC / production API |
| Approved origin ASNs | ASNs permitted to originate | AS64510 |
| Approved more-specifics | Are subprefixes allowed? | No |
| ROA maxLength | Approved maximum length | /24 |
| Transit/peers | Carriers, relationships, contacts | Provider-A / Provider-B (fictional) |
| IRR records / route policy | Filter-supporting data | Managed internal reference |
| DDoS mitigation plan | When origin/prefix may shift, who approves | Per playbook and agreement |
| Monitors | Collectors, route alerts, probes | NOC + SOC |
| Change ticket/version | Change status and expiration | RT-CHG-004 |

**Never auto-copy all currently observed routes into an allowlist**: an anomalous already-accepted route would get codified as "valid." Registries must stem from resource rights and business decisions.

### 11.2. Controlled BGP/ROA Change Process

1. **Request:** which prefix/ASN needs editing, why, who owns it, and is resource authority proven?
2. **Impact analysis:** IPv4/IPv6, more-specifics, ROA maxLength, IRR, ISP prefix filters, upstream shifts, DDoS.
3. **Security review:** route-leak risk, origin mismatch, trust-boundary shift, cloud/VPN route impacts.
4. **Pre-test:** validate intended route data via authorized lab model or route-policy simulator; never test announcements on the Internet.
5. **Approval:** network/NOC and service owners per process; align change window and contacts.
6. **Execution:** only authorized users/pipelines edit ROAs, BGP export/import policies, or cloud route tables.
7. **Verification:** vantage points see expected origin/paths, ROV flags no valid route Invalid, apps and HA work.
8. **Monitoring:** watch route churn, latency, peer sessions, traffic, error rates, and advertised lists.
9. **Rollback:** keep appropriate reversal edits ready (restore ROA/rule/route per design) while accounting for cache/propagation lag.
10. **Closure:** archive final configs, observation logs, and exceptions needing review.

### 11.3. Limits of "Instant Rollback"

BGP updates propagate or withdraw on different schedules across networks; **restoring a router config does not make the whole Internet converge immediately**. For RPKI, publishing/syncing updates to validators also incurs architectural latency; monitor both validators and ROV-enforcing routers.

Never promise hard recovery SLAs based solely on DNS TTLs or a single BGP timer. Real recovery depends on peer policies, state, and external cooperation.

### 11.4. Operational Metrics

| Metric | Interpretation | Purpose |
| --- | --- | --- |
| % of prefixes with accurate ROAs | Origin-authorization coverage for managed resources | Spots uncertified prefixes or bad maxLength |
| Observed route Valid/Invalid/NotFound ratios | RPKI data quality and inbound route mix | Separates true Invalids from ROA/validator faults |
| Time from BGP event to alert | Detection latency | Gauges early-detection capability |
| Number of affected vantage points | Observation scope | Avoid equating directly to % of impacted users |
| % of origin/path changes with change tickets | Governance quality | Flags unexplained shifts |
| Route churn and peer flaps | Control-plane stability | Distinguishes carrier/gear faults from attacks |
| Packet loss/latency/availability from client regions | Data-plane impact | Drives response priority |
| Max-prefix events / filter hits | Routes caught/rejected by policy | Measures efficacy without calling every hit an attack |
| Validator freshness and RTR session health | ROV reliability | Prevents mistaking missing data for a clean network |

Break down metrics by IPv4/IPv6, origin AS, provider, vantage region, and service criticality; rising alert counts alone never prove better security.

## 12. Offline Lab Exercise: Detecting Invalid Prefixes and Origins

The goal is to **read simulated routing announcements and classify risk** without modifying live router configs or transmitting BGP updates. Learners can use tables, internal spreadsheets, or self-built offline analysis scripts; **never connect the lab to live Internet BGP**.

### 12.1. Scenario and Approved Data

The lab organization holds two simulated resources:

~~~text
IPv4: 203.0.113.0/24
  Approved origin: AS64510
  ROA: prefix=203.0.113.0/24, maxLength=24, origin=AS64510
  More-specific: not approved

IPv6: 2001:db8:100::/48
  Approved origin: AS64510
  ROA: prefix=2001:db8:100::/48, maxLength=48, origin=AS64510
  More-specific: not approved

Another network: 198.51.100.0/24
  Assume no ROA covers it in the lab dataset.
~~~

AS64510 is the **authorized origin**, AS64520 and AS64530 are allowed intermediate/observing networks in this scenario, and AS64566 is an ASN appearing **outside the approved origin list** for the evaluated prefixes. These are strictly lab labels; **never judge any real-world ASN malicious from a number**.

### 12.2. Simulated BGP Event Set

| ID | Time (UTC) | Prefix | Origin AS | Observed AS_PATH | Event | Vantage Point |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | 09:00:00 | 203.0.113.0/24 | 64510 | 64520 64510 | Announce | collector-A |
| R02 | 09:03:10 | 203.0.113.0/24 | 64566 | 64530 64566 | Announce | collector-A |
| R03 | 09:03:12 | 203.0.113.0/24 | 64566 | 64520 64566 | Announce | collector-B |
| R04 | 09:03:15 | 203.0.113.0/25 | 64566 | 64530 64566 | Announce | collector-A |
| R05 | 09:04:00 | 203.0.113.0/24 | 64510 | 64520 64566 64510 | Announce | collector-B |
| R06 | 09:05:00 | 198.51.100.0/24 | 64520 | 64530 64520 | Announce | collector-A |
| R07 | 09:06:00 | 2001:db8:100::/48 | 64510 | 64520 64510 | Announce | collector-A |
| R08 | 09:06:10 | 2001:db8:100::/49 | 64510 | 64520 64510 | Announce | collector-A |
| R09 | 09:08:00 | 203.0.113.0/24 | 64566 | — | Withdraw | collector-A |
| R10 | 09:09:00 | 203.0.113.0/24 | 64510 | 64530 64510 | Announce | collector-A |

For **Withdraw**, do not interpret the origin AS field as a fresh origin assertion. Withdrawals cancel reachability for that NLRI from the peer/collector's viewpoint, and real BGP withdrawals do not inherently carry an AS_PATH. The origin column on R09 is solely a **label from the prior observed route** attached to this synthetic dataset for analysis, not an attribute of a real withdrawal UPDATE packet.

### 12.3. RPKI and Contextual Classification

| Event | Origin Status vs Lab ROA Set | Initial Assessment |
| --- | --- | --- |
| R01 | **Valid** | Legitimate baseline route; save baseline |
| R02 | **Invalid** | Origin mismatches ROA; investigate without assuming intent |
| R03 | **Invalid** | Strengthens evidence as multiple networks observe odd origin |
| R04 | **Invalid** | Wrong origin and /25 exceeds maxLength /24; many networks may filter /25 |
| R05 | **Valid** by origin | AS_PATH contains unusual AS64566; ROV does not validate relationship path |
| R06 | **NotFound** | No covering ROA in lab data; does not mean guaranteed safe |
| R07 | **Valid** | IPv6 /48 matches ROA |
| R08 | **Invalid** | Origin matches, yet /49 exceeds maxLength /48 |
| R09 | **Do not apply ROV as a new announcement** | Tracks withdrawal at observer A; do not assume full network convergence |
| R10 | **Valid** | Authorized origin returns at observer A; still verify other paths and app impact |

**Two crucial takeaways**:

1. **R05** has a ROA-valid origin yet shows a noteworthy AS path. ROV does not verify the full AS_PATH; BGP relationship data, route collectors, and partner checks are needed to determine if this is a route leak or path manipulation.
2. **R09** does not prove R02 was withdrawn everywhere. Each collector sees only updates from its peers/vantage point, and alternate paths may persist across the network.

### 12.4. Pseudocode for Origin State Evaluation

This is an **educational logic illustration**, not a complete RPKI validator:

~~~text
function validate_origin(route, validated_roas):
    covering = []
    for roa in validated_roas:
        if same_address_family(roa.prefix, route.prefix)
           and route.prefix is_inside roa.prefix:
            covering.append(roa)

    if covering is empty:
        return "NotFound"

    for roa in covering:
        if route.origin_asn == roa.authorized_origin_asn
           and route.prefix_length <= roa.max_length:
            return "Valid"

    return "Invalid"
~~~

This algorithm assumes all input ROAs already passed **signature/certificate-chain and validity checks**. Production systems must handle canonical ASN/prefix formats, publication feeds, caching, expirations, RPKI protocol specifics, and edge cases; never run this pseudocode to drive production routers.

### 12.5. Longest Prefix Match Exercise

Suppose a lab router holds both routes installed:

~~~text
203.0.113.0/24 -> next-hop LEGIT
203.0.113.0/25 -> next-hop UNKNOWN
~~~

Determine which route the FIB picks:

| Destination IP | Better Matching Route | Reason |
| --- | --- | --- |
| 203.0.113.5 | 203.0.113.0/25 | IP falls in /25, longer than /24 |
| 203.0.113.127 | 203.0.113.0/25 | Last address of the first /25 |
| 203.0.113.128 | 203.0.113.0/24 | Outside the first /25 |
| 203.0.113.250 | 203.0.113.0/24 | Outside the first /25 |
| 198.51.100.10 | Neither route matches | Must check other routes/default route |

Assumes both /24 and /25 **were allowed by policy and installed in the FIB**. If the router filtered /25 or didn't select/install it, real results differ. Never use this table to claim a hijacked subprefix automatically propagates across the entire Internet.

### 12.6. Detection Test Scenarios

| Test | Synthetic Data / Condition | Expected Result |
| --- | --- | --- |
| L01 | R01 against matching ROA | Valid, no origin-mismatch incident raised |
| L02 | R02 and R03 across two independent collectors | Correlate into one anomalous-origin case keeping both raw IDs |
| L03 | R04 unapproved subprefix | More-specific alert + RPKI Invalid |
| L04 | R05 AS_PATH change, origin still Valid | Route-path anomaly flagged for review; never label "RPKI Invalid" |
| L05 | R06 with no covering ROA | NotFound; handled by separate policy, not flipped to Valid |
| L06 | R08 /49 exceeds maxLength | Invalid despite matching origin AS |
| L07 | R09 withdraw at collector-A | Update first/last seen for that vantage; do not auto-close entire case |
| L08 | Router ROV cache loses data | Alert pipeline health; do not treat drop in Invalids as fewer incidents |
| L09 | Legitimate origin change under approved ticket | Pre-check ROA/filters/inventory; tag valid change once verified |
| L10 | R02 retried twice by collector | Deduplicate event without inflating impact score |
| L11 | Same prefix pattern across IPv4 vs IPv6 | Never mix up address families |
| L12 | Event time 09:03 ingested at 09:08 | Correlate on event time while recording ingest latency |

### 12.7. Post-Lab Investigation Questions

From R02–R10, write a one-page-max brief covering:

- Approved prefixes and ASNs in the synthetic dataset.
- Which routes are Invalid/Valid/NotFound and why.
- How many collectors saw the unexpected origin, and over what window.
- Which destination addresses are impacted if /25 is accepted/installed in the FIB.
- What data is **missing** to prove true impact: customer BGP best paths, route filtering, flow/app metrics, announcer source/intent.
- Who the playbook contacts, what evidence to share, and how recovery is verified.

Passing requires **separating observations from conclusions** and never issuing live BGP announcement/withdrawal commands from a simulated dataset.

## 13. Special Cases: Multihoming, Anycast, Mitigation, and IPv6

### 13.1. Multihoming Does Not Mean Multiple Origin ASNs

A company can connect to **multiple transit providers** while still originating its prefix with a **single origin ASN**. Two distinct AS_PATHs via two upstreams are completely **normal operations**, so path shifts alone do not prove a hijack.

If two valid origin ASes exist due to a transition design or multi-domain operations, inventory and certify them properly. Never publish ROAs for transit providers' ASNs merely because they appear in AS_PATH.

### 13.2. Anycast and Multi-Site Announcements

**Anycast** serves the same prefix from multiple locations; BGP routes users to whichever site wins local policy. Traffic shifting across regions can reflect maintenance or valid routing adjustments.

However, every authorized site/partner must have a documented **origin and policy**. Monitoring should understand anycast sites and expected shifts while still alerting if an unauthorized origin ASN announces the prefix.

### 13.3. DDoS Mitigation, Scrubbing, and Blackhole Communities

During DDoS attacks, organizations may invoke scrubbing services, controlled route diversion, or **remotely triggered black hole (RTBH)** per contract. These route shifts alongside outages can resemble hijacks on dashboards.

When designing:

- Document **authorized prefixes/ASNs and announcement triggers** for the provider.
- Verify ROA, prefix-filter, and upstream route-acceptance compatibility.
- Use special communities **strictly per contract and limits**, controlling activation permissions.
- Alert if mitigation triggers outside playbooks or persists past approved windows.
- Distinguish intentional defensive blackholing from unauthorized route hijacking.

Never assume a **scrubber's origin ASN must differ from your normal origin**; service architecture dictates this. Confirm with the provider before publishing ROAs or altering policies.

### 13.4. IPv6 and Dedicated Control Scope

IPv6 uses distinct prefixes and maxLength values from IPv4; protecting **203.0.113.0/24** with a ROA offers zero protection to **2001:db8:100::/48**. Ensure:

1. Inventory of allocated and advertised IPv6 prefixes.
2. Dedicated IPv6 ROAs/ROV and prefix filters.
3. Route-collector monitoring capable of observing IPv6.
4. Verification of DNS AAAA records, dual-stack apps, and real paths.
5. Subprefix policies aligned with partner norms; never assume peers accept prefixes longer than /48.

A service may keep working over IPv4 while IPv6-preferring clients hit an anomalous route; check both address families during incident triage.

## 14. Case Study: Investigating an Anomalous Origin-AS Alert

Suppose at 09:03 UTC, monitoring for **203.0.113.0/24** receives:

- One collector sees **203.0.113.0/24 origin AS64566**.
- Validator flags **Invalid** against ROA 203.0.113.0/24 origin AS64510 max24.
- A second collector sees origin AS64566 two seconds later.
- Probes from Region A time out, while Region B still succeeds over HTTPS.
- Route monitoring sees **203.0.113.0/25** at one vantage point.
- No change ticket exists for a new origin or more-specific prefix.

### 14.1. Formulating and Testing Hypotheses

| Hypothesis | Supporting Evidence | What to Verify Before Concluding |
| --- | --- | --- |
| Origin hijack / misorigination | Unauthorized origin, RPKI Invalid, multiple observers | Contact owner and ISP; is there an unlogged valid transition? |
| More-specific diversion | Anomalous /25 appears | Did Region A networks accept/install /25, and are affected IPs inside /25? |
| Route leak | AS_PATH contains unexpected AS | Origin and import/export relationships; RPKI Valid does not disprove a leak |
| DNS error | One region times out HTTPS | Does DNS return the same IP, or do A/AAAA records diverge? |
| Backend fault | Probe fails in only one region | App/edge health, TLS, firewall/flow logs, latency |
| Approved change | No ticket found | Check owner, mitigation provider, late change updates |

### 14.2. Appropriate Interim Conclusion

There are **origin announcements mismatching the ROA observed across multiple points**, paired with **reachability degradation in one region**. This is a **high-priority routing incident requiring urgent investigation**, though insufficient yet to prove malicious intent, traffic interception, or data leakage.

SOC/NOC should preserve evidence, contact upstreams and resource owners, inspect own route exports/ROAs, evaluate regional paths, and execute approved mitigations. If signs point to clients hitting an unauthorized endpoint, app teams should also inspect TLS/auth/data logs.

### 14.3. Verifying After ISP Fixes the Route

One collector stops seeing AS64566 while another still shows it. This can stem from convergence lag, per-network filtering, update delays, or persistence in another region. Do not close the case yet.

To confirm recovery:

- Representative collectors show the rightful origin.
- No unauthorized /25 announcements remain visible.
- Probes in Regions A/B and impacted zones recover.
- No new RPKI Invalid alerts appear for your valid routes.
- App/network errors return to acceptable baselines.
- ISP contacts confirm remediation and any temporary configs were reviewed.

## 15. Routing Security Review Checklist

### 15.1. Resource Rights and RPKI

- [ ] Complete inventory of IPv4/IPv6 prefixes, ASNs, owners, services, and authorized announcing partners.
- [ ] ROAs match exact prefixes, **origin ASNs, and MaxLength**; no unjustified wide maxLength.
- [ ] Multihoming, anycast, DDoS mitigation, and ASN-migration cases are documented and approved.
- [ ] RPKI data validity/dates, validator/cache health, and router connections are monitored.
- [ ] Process exists to fix faulty ROAs before enforcing Invalid drops that could break valid routes.
- [ ] Multi-vantage monitoring tracks origins and more-specific prefixes.

### 15.2. BGP Policies and Control Plane

- [ ] Every peer has a defined relationship/ASN and matching inbound/outbound prefix/route policies.
- [ ] Export policies never re-advertise provider/peer-learned routes outside agreements.
- [ ] Customer routes are gated by prefix/ASN policies and IRR/RPKI where feasible.
- [ ] Prefix-length and max-prefix policies fit IPv4/IPv6 without inadvertently blocking needed routes.
- [ ] Peer sessions enforce control-plane protection, router RBAC, and logging.
- [ ] Special communities/RTBH or DDoS triggers have strict permission bounds, owners, and controls.
- [ ] Route configuration edits are versioned, reviewed, audited, and rollback-ready.

### 15.3. Internal, Cloud, and Hybrid Routing

- [ ] On-prem/IGP uses neighbor authentication and management protection per protocol/device.
- [ ] Cloud route tables, VPN BGP, and VRF import/export policies enforce scoped IAM/ACLs.
- [ ] Next-hop or tunnel changes do not create unintended firewall/segmentation bypasses.
- [ ] 0.0.0.0/0 and ::/0 routes and contracted default advertisements/imports are verified.
- [ ] Stateful/NAT return traffic still traverses enforcement points during failover.
- [ ] User/Wi-Fi networks are protected against unauthorized gateways/RA/DHCP within appropriate scope.

### 15.4. Monitoring and Response

- [ ] Alerts exist for **unexpected origin**, **more-specific**, **path change**, **suspected route leak**, **ROA/ROV drift**, and telemetry loss.
- [ ] Events include prefix, address family, ASN, AS_PATH, observer, timestamp, RPKI state, owner, and raw log links.
- [ ] Events correlate against **approved origin inventory**, change calendar, and DDoS mitigation status.
- [ ] Active TCP/TLS probes and app checks run from critical customer regions.
- [ ] SOC/NOC holds ISP/peer and resource-owner contacts plus prebuilt evidence templates.
- [ ] Automation never alters routes or blocks ASNs outside approved bounds.
- [ ] Post-incident reviews cover blind spots, residual risk, and filter/ROA updates.

## 16. Design Exercise and Review Questions

### 16.1. Capstone Prompt

An enterprise operates:

- Public IPv4/IPv6 prefixes and its own origin AS.
- Two BGP transit links, a BGP VPN to cloud, and production VPC/VNet networks.
- API services behind WAF/reverse proxy, public DNS, and private DNS for backends.
- Segmentation firewalls across Web, Application, and Database tiers.
- Edge NIDS/IPS and a SIEM ingesting BGP, DNS, firewall, and application events.
- A DDoS mitigation contract that may shift prefix announcements under procedure.

Design a **Route Hijacking Defense and Monitoring** architecture containing:

1. **Network diagram** marking ASes, BGP peers, public links, VPN, trust boundaries, firewalls, WAF, DNS, SIEM, and data zones.
2. **Prefix/ASN inventory** and target ROAs with maxLength across IPv4 and IPv6, justifying why values are minimal.
3. **Import/export policies** for both transits and cloud VPN, stating which routes must never leak across links.
4. **Alert indicator table** covering unexpected origins, more-specifics, route leaks, and unauthorized internal route edits.
5. **Synthetic dataset** containing at least one Valid, one origin-Invalid, one maxLength-Invalid, one NotFound, and one origin-Valid route leak.
6. **Verification tests** across control and data planes, spanning at least three vantage points and tiered service criticality.
7. **Response playbook** with triage classification, upstream contacts, evidence preservation, and rollback.
8. **Application controls** limiting harm during path diversion: TLS/mTLS, authentication/authorization, HA, and redundant paths.

**Self-assessment criteria:** never equate RPKI Valid with a safe AS_PATH; never assume subprefixes propagate everywhere; distinguish origin hijacks from route leaks; never send test routes to the Internet; include verification tests and clear ownership.

### 16.2. Review Questions

**Q1.** How does route hijacking differ from DNS hijacking?

*Hint:* Route hijacking affects IP paths/next hops toward network addresses; DNS hijacking alters name → IP resolution. Both can strike concurrently yet require separate evidence.

**Q2.** Why does a router holding both 203.0.113.0/24 and 203.0.113.0/25 in its FIB usually pick /25 for 203.0.113.42?

*Hint:* Longest prefix match favors the more-specific route **if both are installed**. That differs from BGP best-path selection for a single prefix.

**Q3.** Which RPKI ROA fields matter most for ROV?

*Hint:* Prefix, authorized origin ASN, MaxLength, and object certification validity.

**Q4.** Given ROA 203.0.113.0/24, AS64510, maxLength 24, what is the status of 203.0.113.0/25 origin AS64510 against a ROA set containing only this ROA?

*Hint:* **Invalid**, because /25 exceeds maxLength /24 despite the matching ASN.

**Q5.** Does "RPKI NotFound" mean a route is benign and verified?

*Hint:* No. No covering ROA exists to validate origin; rely on policies and corroborating evidence.

**Q6.** Why can a route leak test RPKI Valid?

*Hint:* The origin ASN may satisfy the ROA while an intermediate AS exports the route across an unauthorized relationship; ROV does not validate full export policies or AS paths.

**Q7.** Does BGP peer session authentication replace prefix filtering?

*Hint:* No. A legitimate peer can still advertise wrong prefixes due to misconfiguration or compromise.

**Q8.** A BGP monitor sees a new origin while the app still returns HTTP 200. Can you close the alert?

*Hint:* Not yet. Traffic may be detouring through an unintended path and still reaching the app, or only specific networks/addresses are affected. Check ROAs, owners, route policies, and vantage points.

**Q9.** Why can't you conclude every network is affected when two collectors observe an anomalous route?

*Hint:* Each AS enforces distinct filters, policies, vantage positions, and path choices; collectors do not represent every customer.

**Q10.** If an organization connects to two ISPs, must it publish ROAs for both ISPs' ASNs?

*Hint:* Not by default. If the enterprise originates its own prefix, ISPs serve purely as transit in AS_PATH. Add another origin ASN only when it truly originates the prefix under the service model.

**Q11.** Does ROV accurately detect every unauthorized route announcement?

*Hint:* No. ROV checks only origin against ROAs; it cannot guarantee AS_PATH accuracy or prevent route leaks, and only takes effect where enforced by policy.

**Q12.** Does a route hijack allow an attacker to decrypt TLS?

*Hint:* No. Proper TLS/certificate/hostname validation continues protecting confidentiality and peer authentication; availability may still suffer.

**Q13.** If a prefix suddenly turns RPKI Invalid after changing DDoS mitigation providers, what should you do first?

*Hint:* Check prefix, contracted origin ASN, ROA/MaxLength, route policy, and change tickets; fix wrong records rather than disabling ROV or blindly widening ROAs.

**Q14.** Why monitor IPv6 separately?

*Hint:* IPv6 prefixes/ROAs/prefix lengths/propagation and app paths can diverge from IPv4; IPv4 controls do not cover AAAA records or IPv6 routes.

**Q15.** When the NOC receives a BGP origin-mismatch alert, what evidence should be saved first?

*Hint:* Prefix, origin/path, RPKI state and ROA snapshot, observer/peer, timestamp, logs/config diffs, and probe outputs; separate observed facts from intent claims.

## 17. Summary

- **Route hijacking** is the risk of an unauthorized prefix or IP path diversion causing blackholes, interception paths, or degradation. **Route leaks** typically involve **export/import relationship errors** and can occur with valid origins.
- **Longest prefix match** explains subprefix impact once accepted and installed in the FIB; there is no guarantee every Internet network accepts a subprefix.
- **RPKI ROAs define authorized origin ASes and MaxLength; ROV classifies Valid, Invalid, NotFound.** ROV does not validate the full AS_PATH, replace import/export policies, or take effect without router enforcement.
- **Accurate ROAs and prefix/ASN inventories** are essential: faulty ROAs cause ROV networks to drop valid routes; multihoming, anycast, ASN changes, and DDoS plans need controlled updates.
- **Layered defense** spans prefix filtering, ROV, BGP relationships, peer/control-plane hardening, router RBAC, internal/cloud/VPN route policies, and network segmentation.
- **Contextual monitoring** blends multi-vantage BGP updates, ROAs/IRR, route policies, DNS, flow logs, TLS/API probes, and SIEM. A path shift never proves data theft or attack success on its own.
- **Incident response must separate origin hijacks, route leaks, and misconfigurations**, preserve evidence, coordinate with resource holders/ISPs, measure live impact, and verify recovery across multiple networks.
- **The safest practice for learners** is analyzing synthetic/offline routing datasets, writing intent-driven policies, and drafting playbooks; any routing edits outside labs require formal authority and operational procedures.
