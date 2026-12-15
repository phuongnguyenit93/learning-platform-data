# Prefix Filtering: Controlling Learned and Advertised Routes

An enterprise connects to an Internet service provider over BGP. The enterprise is authorized to advertise `203.0.113.0/24`, yet a misconfiguration causes its router to also send `0.0.0.0/0` or another network's block. If the provider trusts everything received, that mistake can divert huge volumes of traffic, disrupt services, or trigger a **route leak**. Conversely, if the enterprise accidentally accepts unwanted routes from upstream, internal traffic may flow the wrong way.

**Prefix filtering** is the technique of setting policies to **permit or deny network address prefixes** during route exchange or routing-table insertion. Especially in BGP, prefix filtering answers:

- From a neighbor, which networks do we **accept learning**?
- Which networks are we **permitted to advertise** to that neighbor?
- Does route specificity—such as `/24`, `/25`, or `/32`—comply with policy?
- How should we respond if a neighbor unexpectedly sends a default route, an overly broad block, or an unauthorized prefix?

In **SECURITY_NETWORK_SECURITY**, prefix filtering is a defensive layer of **Routing security**, complementing VLAN/VRF segmentation, firewalls, VPNs, IDS/IPS, DNS, and network monitoring. It restricts **trusted and propagated routing information**, rather than directly inspecting HTTP payloads or authenticating users like WAF/IAM.

After this lesson, you can:

1. Read IPv4/IPv6 prefixes and distinguish route prefixes from host addresses and packet filtering.
2. Correctly interpret prefix-list matching with `ge`, `le`, prefix lengths, and `deny` clauses.
3. Design **inbound/import** and **outbound/export** filtering for BGP neighbors by customer, provider, and peer roles.
4. Understand why prefix filtering curbs route leaks/hijacks yet **does not replace** RPKI origin validation, AS-path policies, or BGP session authentication.
5. Design policies with safe deployment guardrails: authorized prefix lists, controlled changes, route-count monitoring, pre/post tests, and rollback.
6. Troubleshoot **missing routes**, **lost connectivity**, **rejected routes**, or **accidental advertisements** using RIB, BGP table, and route-policy evidence.

> **Illustrative addresses:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges, not public Internet routes. ASNs `65000–65534` in examples are private ASNs. Never use these examples as production BGP configurations.

## 1. What Is Prefix Filtering?

In routing, a **prefix** represents a block of addresses via network address and prefix bit length. A route might carry `10.20.0.0/16`, `203.0.113.0/24`, or `2001:db8:1200::/48`. Prefix filtering checks whether **advertised/received routes** conform to policy.

Example:

```text
Neighbor customer AS65010
    |
    | BGP UPDATE:
    |   203.0.113.0/24      (registered in example)
    |   198.51.100.0/24     (unauthorized)
    |   0.0.0.0/0           (unintended default route)
    v
Router provider AS65000
    |
    +-- Prefix-list IN:
          ALLOW 203.0.113.0/24
          DENY  all remaining prefixes
```

With **inbound** prefix filtering, a router prevents non-compliant routes from being accepted at ingress per policy. With **outbound** prefix filtering, a router restricts which routes it advertises to a neighbor. **Each direction must be evaluated separately**.

### 1.1. Prefix Filtering vs Packet Filtering

| Criterion | Routing Prefix Filtering | Firewall/Packet Filtering |
|---|---|---|
| Target inspected | **Route info**: network prefixes in RIB/BGP UPDATEs or route policies | **Packets/flows** carrying source–destination IPs, protocols/ports, state |
| Goal | Decide which routes are learned/advertised/used at the enforcement point | Decide which traffic may cross a boundary |
| Typical action | Accept/reject route; optionally modify attributes in policy | Allow/drop/reject/log packet or session |
| Example | Accept only `203.0.113.0/24` from customer | Allow `10.20.10.0/24` to API TCP/443 |
| Does not directly solve | Who uses an IP or which app login is allowed | Whether inter-AS routes are properly advertised |

Some platforms let you reuse prefix-list structures in both routing policies and packet filters. **Security semantics depend on where the policy is attached**; similar syntax never guarantees enforcement at the same network layer.

### 1.2. Prefixes, Subnets, and Routes

Suppose:

```text
10.20.0.0/16       covers addresses from 10.20.0.0 to 10.20.255.255
10.20.10.0/24      resides inside 10.20.0.0/16
10.20.10.128/25    resides inside 10.20.10.0/24
10.20.10.50/32     is an IPv4 host-route prefix
```

A prefix is **more-specific** when it has a longer prefix length and falls within a broader prefix, e.g., `/25` inside `/24`. **Less-specific** is the reverse, e.g., `/16` covering `/24`.

In the forwarding table, routers normally select paths via **Longest Prefix Match** among usable routes. Thus, if a `/25` route appears alongside a `/24`, traffic to `/25` addresses can follow the `/25` next hop even while the `/24` still exists. This is one reason more-specific advertisements require strict control.

**Filtering a `/24` says nothing automatically about `/25`** unless you understand matching syntax and length-specificity rules.

## 2. Routing Concepts Needed Before Filtering

### 2.1. Control Plane, RIB, and FIB

| Component | Role | Operational Question |
|---|---|---|
| **Control plane** | Learns, advertises, and selects paths via protocols like BGP/OSPF | Which routes did the neighbor send? |
| **BGP Adj-RIB-In / Received routes** | Routes received from a neighbor per platform capability and representation | Did the route reach the router, and where did import policy reject it? |
| **Loc-RIB / BGP best path** | BGP routes evaluated/selected per algorithm and policy | Was the route chosen as best path? |
| **Global/VRF routing table (RIB)** | Routes chosen by protocol and admin preference, possibly from other sources | Was the prefix installed as a usable route? |
| **Forwarding table (FIB)** | Data driving actual packet forwarding | Which next hop can forward traffic? |

Table names, pre/post-policy positions, and visibility of rejected routes vary across routers/vendors. A route **permitted by a prefix-list** may still **fail to become best path**, miss FIB installation, or be rejected by another policy.

### 2.2. BGP Peering and Trust Boundaries

BGP (Border Gateway Protocol) exchanges reachability between Autonomous Systems (**ASes**) or inside an AS. An eBGP neighbor may be:

- **Customer/downstream:** entity connecting through your network, normally permitted to announce prefixes belonging to itself or authorized sub-customers.
- **Upstream/transit provider:** carrier providing reachability to the rest of the Internet.
- **Settlement-free/paid peer:** lateral network exchanging an agreed route set.

These are common descriptions, **not replacements for real contracts and routing policies**. Multi-tier models, IXP route servers, hybrid transit, private peering, customers-of-customers, and technical constraints may exist.

**An Established BGP neighbor session does not prove safe route exchange.** A session can establish cleanly and promptly learn/advertise unauthorized prefixes if policies are faulty.

### 2.3. Inbound and Outbound Are Relative to the Configured Router

```text
Customer AS65010                 Provider AS65000                Transit AS65020
      |                                 |                               |
      |--- advertise prefix ---------->|                               |
      |       IN at provider           |---- advertise ------------->  |
      |                                |        OUT at provider        |
      |<-- receive routes -------------|<---- receive routes ----------|
      |       OUT at provider          |         IN at provider        |
```

When reading `in`/`out` policies, always ask **which router, which neighbor, and which address family?** The provider's inbound policy on a customer-facing neighbor corresponds to the customer's outbound direction; both sides should coordinate, yet **never rely on your partner to enforce your own controls for you**.

## 3. IP Prefix-List Matching Mechanics

A prefix-list normally contains ordered entries, each defining a candidate network/prefix, accepted prefix-length range, and permit/deny action.

Cisco IOS/FRRouting-style syntax example:

```text
ip prefix-list PL-EXAMPLE seq 10 permit 10.20.0.0/16
ip prefix-list PL-EXAMPLE seq 20 permit 10.30.0.0/16 ge 24 le 24
ip prefix-list PL-EXAMPLE seq 100 deny 0.0.0.0/0 le 32
```

Explanation:

1. `seq 10 permit 10.20.0.0/16` matches **exact** route `10.20.0.0/16` when neither `ge` nor `le` is present.
2. `seq 20 permit 10.30.0.0/16 ge 24 le 24` matches `/24` prefixes **inside** `10.30.0.0/16`—not `/16`, `/23`, or `/25`.
3. `seq 100 deny 0.0.0.0/0 le 32` acts as a catch-all covering all IPv4 prefixes in the example; after the permits above, remaining routes are denied. Many prefix-lists enforce an **implicit deny** if no entry matches; know your platform's semantics.

**Warning:** placing `deny 0.0.0.0/0 le 32` **first** in a sequential list blocks every IPv4 route before reaching permit rules below.

### 3.1. Base Prefix, `ge`, and `le`

- **Base prefix** bounds the address block within which the candidate route must fall.
- **`ge N`** sets the **minimum** accepted prefix length.
- **`le M`** sets the **maximum** accepted prefix length.
- Prefix bit counts must fall within the address family range (IPv4 `0–32`, IPv6 `0–128`).

Examples:

| Entry | `10.20.0.0/16` | `10.20.10.0/24` | `10.20.10.128/25` | `10.21.10.0/24` |
|---|---|---|---|---|
| `permit 10.20.0.0/16` | Match | No | No | No |
| `permit 10.20.0.0/16 le 24` | Match | Match | No | No |
| `permit 10.20.0.0/16 ge 24 le 24` | No | Match | No | No |
| `permit 10.20.0.0/16 ge 24 le 28` | No | Match | Match | No |

Every row above still requires **falling inside the base prefix**; a `/24` outside `10.20.0.0/16` never matches despite having length `/24`.

### 3.2. Exact Prefixes and More-Specifics

This difference frequently causes mistakes:

```text
permit 203.0.113.0/24
```

Typically allows only the exact `203.0.113.0/24` route.

```text
permit 203.0.113.0/24 le 25
```

Allows the `/24` route plus `/25` more-specifics inside that `/24`.

If you want only `/25`s inside `/24` and **not `/24` itself**, specify matching length bounds:

```text
permit 203.0.113.0/24 ge 25 le 25
```

Permitted lengths **must come from genuinely authorized prefix records**, never widening to more-specifics just because syntax allows it. A `/25` permitted on your router does not guarantee external Internet networks will accept or use it; other networks enforce their own length policies.

### 3.3. Catch-All and Default Route

```text
0.0.0.0/0            # Exact IPv4 default route prefix only
0.0.0.0/0 le 32      # Matches all IPv4 prefixes
::/0                 # Exact IPv6 default route only
::/0 le 128          # Matches all IPv6 prefixes
```

In a prefix-list, `deny 0.0.0.0/0` **does not mean** `deny all IPv4`: it denies only the **default route** absent length modifiers. Confusing `0.0.0.0/0` in a **packet ACL** with prefix-list semantics produces unintended policies.

### 3.4. IPv6 Prefix-Lists

IPv6 requires separate controls per address family and vendor syntax:

```text
ipv6 prefix-list PL-CUSTOMER6 seq 10 permit 2001:db8:1200::/48
ipv6 prefix-list PL-CUSTOMER6 seq 100 deny ::/0 le 128
```

An IPv4 entry offers zero protection for IPv6 NLRI; when a neighbor runs both IPv4 and IPv6, deploy policies across **both address families**. The IPv6 prefix here is strictly for lab/documentation use and must never be advertised externally.

## 4. Both Sides Need Policies: Import and Export

### 4.1. Inbound/Import Prefix Filtering

For a provider receiving routes from a customer:

```text
CUSTOMER AS65010 → PROVIDER AS65000
Authorized info:
    IPv4 203.0.113.0/24
    IPv6 2001:db8:1200::/48

Provider policy:
    IN: accept only authorized prefixes with permitted prefix lengths
```

If the customer accidentally advertises a default route or another AS's prefix, the **provider should reject it** at import policy. If the customer has its own downstream networks, lists must derive from authorizations and customer policies rather than blindly assuming one AS maps to a single prefix.

### 4.2. Outbound/Export Prefix Filtering

Customers should **actively filter outbound routes**:

```text
CUSTOMER AS65010 → PROVIDER AS65000
Customer policy:
    OUT: send only 203.0.113.0/24 and 2001:db8:1200::/48
```

This stops the customer router from leaking internal networks, routes learned from another ISP, or unintended defaults. **Both import and export need controls**, as you can never rely on every neighbor configuring theirs cleanly.

### 4.3. Export Policy by Neighbor Role

| Relationship | Common Principle | Risk Without Filtering |
|---|---|---|
| Customer → Provider | Only authorized customer prefixes; restrict re-advertising upstream/peer routes | Route leaks, unauthorized originations |
| Provider → Customer | Usually default route or agreed route set; controlled exports | Unwanted route pushes, excessive route counts |
| Peer ↔ Peer | Usually own network and own customers' routes per agreement | Transit-route leaks between two peers |
| Provider → Provider | Never export upstream/peer routes to another upstream unless transit policy authorizes | Violates routing economics, wide-scale route leaks |
| Internal iBGP/VRF | Import/redistribute only needed routes to target VRFs/sites | Cross-zone route leaks, blackholes |

This is a **common routing policy model**, not an absolute law for every network. Base decisions on transit contracts, service types, AS topology, and approved exceptions.

## 5. Designing a Policy for a Simulated Network

Consider the topology:

```mermaid
flowchart LR
    C["Customer<br/>AS65010<br/>203.0.113.0/24<br/>2001:db8:1200::/48"] --- P["Provider<br/>AS65000<br/>Edge router"]
    P --- U["Transit<br/>AS65020"]
    P --- X["Peer<br/>AS65030"]
```

The provider must:

1. Accept only **customer-authorized** prefixes on the customer-facing session.
2. Block the customer from injecting default routes or unlisted routes.
3. Export to transit/peers only routes permitted by contract, never blindly turning every newly learned route into a valid Internet export.
4. Bound abnormal route counts and investigate whenever the customer modifies prefixes.
5. Apply IPv4 and IPv6 policies **independently** across enabled address families.

### 5.1. Policy Matrix Before Writing Commands

| Neighbor | Direction | AFI/SAFI | Permitted Route Set | Behavior for Other Routes |
|---|---|---|---|---|
| Customer AS65010 | IN | IPv4 unicast | Exact `203.0.113.0/24` | Deny, log anomaly |
| Customer AS65010 | IN | IPv6 unicast | Exact `2001:db8:1200::/48` | Deny |
| Customer AS65010 | OUT | IPv4 unicast | Default route **if agreed** and origination conditions met | Do not advertise other routes |
| Transit AS65020 | OUT | IPv4/IPv6 | Valid prefixes authorized for transit/export | Deny routes learned from unauthorized sources |
| Peer AS65030 | OUT | IPv4/IPv6 | Own/customer prefixes permitted to peer | Never export routes learned from other providers/peers |

**Illustrative assumption:** the provider verified the customer's authority for those two prefixes. In production, evidence can include contracts, customer records, IRR/route objects, ROA/RPKI, and manual verification; no single source proves complete transit rights.

### 5.2. Narrow, Controlled Prefix Allowlists

Absent an explicit need for more-specifics, **exact prefix matching** is easiest to understand and audit. If a customer truly needs to announce `/24` and `/25`, evaluate:

- Which `/25`s are genuinely owned and needed?
- Do carriers/peers accept that length?
- Do RPKI `maxLength` and IRR route objects align?
- Does splitting routes alter longest-prefix-match or cause asymmetric traffic?
- Must the `/24` aggregate remain announced to avoid blackholes where long prefixes are filtered?

**Avoid setting `le 32` by default on an IPv4 aggregate** or `le 128` on an IPv6 aggregate without clear need. Doing so invites unintended routes, bloats tables, and widens impact surfaces.

## 6. FRRouting-Style Prefix-List and Route-Map Example

This is an **illustrative config for a test router**, using FRRouting/Cisco-style CLI syntax. Never apply directly to production: route-filtering syntax and behavior vary by router OS, version, peer-group, VRF, and address family. IPs/ASNs here are documentation values.

### 6.1. Allowed Prefix List from Customer

```text
ip prefix-list PL-FROM-CUST-V4 seq 10 permit 203.0.113.0/24
ip prefix-list PL-FROM-CUST-V4 seq 100 deny 0.0.0.0/0 le 32

ipv6 prefix-list PL-FROM-CUST-V6 seq 10 permit 2001:db8:1200::/48
ipv6 prefix-list PL-FROM-CUST-V6 seq 100 deny ::/0 le 128
```

The trailing `deny all` statements are **explicit for teaching**, as many prefix-lists enforce an implicit deny. They do not mean "block all packets"—they reject **routes failing the allow rules** when evaluated as a route filter.

### 6.2. Inbound Route-Maps per Address Family

```text
route-map RM-CUSTOMER4-IN permit 10
 match ip address prefix-list PL-FROM-CUST-V4

route-map RM-CUSTOMER4-IN deny 100

route-map RM-CUSTOMER6-IN permit 10
 match ipv6 address prefix-list PL-FROM-CUST-V6

route-map RM-CUSTOMER6-IN deny 100
```

Concept:

- `permit 10` accepts only routes matching the corresponding prefix-list.
- All other routes hit the trailing deny clause or system implicit deny.
- If additional route-maps or policy chains apply, evaluate the **net effective policy** rather than one stanza alone.

### 6.3. Attaching Inbound to the BGP Neighbor

```text
router bgp 65000
 neighbor 192.0.2.2 remote-as 65010
 neighbor 2001:db8:ffff::2 remote-as 65010
 !
 address-family ipv4 unicast
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 route-map RM-CUSTOMER4-IN in
 exit-address-family
 !
 address-family ipv6 unicast
  neighbor 2001:db8:ffff::2 activate
  neighbor 2001:db8:ffff::2 route-map RM-CUSTOMER6-IN in
 exit-address-family
```

The enforcement point shown is **provider router AS65000, inbound from customer AS65010**. The two IPv4/IPv6 neighbor addresses represent illustrative sessions. One BGP session can also negotiate multiple address families; configure per real architecture rather than assuming two physical/logical sessions are always required.

These commands demonstrate only **import filtering**, not a complete Internet deployment:

- Missing BGP transport/routing to neighbors, update-source, TTL, authentication, route-reflector/VRF, or environment-specific session options.
- Missing route exports to transit/peers or default origination to customers.
- Missing AS-path/origin validation, max-prefix, logging, and monitoring.
- A BGP session showing `Established` does not prove prefixes appear in the FIB; verify best-path selection and next hops.

### 6.4. Outbound Example: Exporting Only the Defined Set

On the **customer AS65010** side, one approach is:

```text
ip prefix-list PL-MY-EXPORT4 seq 10 permit 203.0.113.0/24
ipv6 prefix-list PL-MY-EXPORT6 seq 10 permit 2001:db8:1200::/48

route-map RM-MY4-OUT permit 10
 match ip address prefix-list PL-MY-EXPORT4

route-map RM-MY6-OUT permit 10
 match ipv6 address prefix-list PL-MY-EXPORT6
```

Then **attach the `out` route-map** under the matching neighbor and address family on the customer router. In real configs, verify the source route exists in BGP per origination rules/policies, the next hop is valid, the prefix is authorized, and RPKI/IRR records match.

**A prefix-list `permit` does not originate a route by itself.** For instance, `permit 0.0.0.0/0` only allows exporting a default route if the router actually holds/originates a valid default route per platform rules; it never conjures one up.

### 6.5. Why Is `permit any` on Export Dangerous?

Example:

```text
ip prefix-list PL-ANY seq 10 permit 0.0.0.0/0 le 32
```

Used in an outbound policy without additional constraints, it can permit **every IPv4 route passed by the rest of the BGP export pipeline**. As soon as the router adds another upstream or learns internal routes, export scope expands unpredictably. Filter strictly by authorized prefixes, neighbor relationships, and BGP attributes.

## 7. Preventing Route Leaks and Prefix Hijacking

### 7.1. Route Leak

A **route leak** is route propagation violating expected routing policy—e.g., an intermediate network accidentally exporting routes learned from one provider/peer to another provider/peer lacking a transit relationship.

```text
Provider A ---- Intermediate AS / Customer ---- Provider B
                          |
       Learns routes from Provider A and advertises to Provider B
       despite having no policy permission to provide transit
```

**Export filtering** is a vital guard: the intermediate AS must not export provider/peer-learned routes to improper neighbors. **Import filtering** by receivers helps too, yet cannot rely solely on prefix filtering because leaked routes often carry genuine Internet prefixes. Add **AS-path/community/role-aware policies** alongside leak-prevention controls like **BGP Roles/OTC (Only-to-Customer)** where supported and deployed.

### 7.2. Prefix Hijacking and More-Specific Hijacks

A prefix hijack happens when a network's route is advertised erroneously or without authority; depending on propagation and receiver policies, traffic can be diverted, blackholed, or affected across part of the Internet.

Example:

```text
Valid AS:        203.0.113.0/24     → next hop A
Unauthorized AS: 203.0.113.128/25   → next hop B
```

Because routers usually apply longest prefix match, `/25` can win for half the block wherever **the `/25` route is accepted**. On the public Internet, many networks cap accepted prefix lengths, so never claim `/25` is guaranteed to propagate worldwide.

Prefix filtering built on authorized lists and max lengths blocks bad routes **within the scope of deployed sessions/policies**. Because it cannot enforce filters across the entire Internet, pair it with origin validation and monitoring.

### 7.3. Aggregation and Deaggregation

An enterprise holding `203.0.113.0/24` may wish to advertise the `/24` aggregate; sometimes ops splits out more-specifics for traffic steering. **Deaggregation**:

- Increases routing-table size.
- Can shift paths via longest-prefix match.
- Must satisfy ISP/peer length policies.
- Must align with ROA `maxLength`, IRR, and system caps.
- May fail globally if networks drop overly specific prefixes.

Favor **minimum necessary announcements** to curb complexity. Many public networks apply common norms such as IPv4 `/24` and IPv6 `/48`, yet these are **not mandatory BGP limits**; each carrier keeps specific rules and exceptions.

## 8. How Prefix Filtering Differs from RPKI/ROV and IRR

### 8.1. Prefix Allowlists from Authorization Data

Prefix filtering asks: "**Does local policy allow receiving/advertising this prefix on this session?**" Allowlists can draw from contracts, owner-provided data, IPAM inventories, and verification records.

If an allowlist goes stale or wrong, valid routes get blocked or unauthorized ones slip through. Every list needs an owner, evidence source, update workflow, and monitoring.

### 8.2. RPKI Route Origin Validation

**Resource Public Key Infrastructure (RPKI)** supports validating **origin AS** announcement rights for prefixes via **Route Origin Authorizations (ROAs)**. When routers perform **Route Origin Validation (ROV)**, BGP routes classify into common states:

| State | High-Level Meaning |
|---|---|
| **Valid** | Matching covering ROA exists with satisfying origin AS and prefix length. |
| **Invalid** | Covering ROA data exists, yet none permits the route's prefix-length/origin-AS combination. |
| **NotFound** | No suitable ROA found to judge origin validity from current validation data. |

Example ROA:

```text
Prefix:      203.0.113.0/24
Origin AS:   65010
MaxLength:   24
```

In this synthetic scenario, a BGP route with origin AS65010 and `/24` matches origin and length. Advertising `203.0.113.0/25` with origin AS65010 fails a `MaxLength=24` ROA even though `/25` sits inside `/24`. A `/24` with any other origin AS also fails unless another matching ROA exists.

ROV **does not verify the full AS_PATH** and cannot prevent valid-origin routes from leaking via intermediaries. A `Valid` route can still be sent to a neighbor **violating AS business relationships**. Nor does RPKI replace ACLs/firewalls.

### 8.3. IRR Route Objects

The **Internet Routing Registry (IRR)** holds `route`/`route6` objects, AS-SETs, and policy hints used by many carriers to generate customer allowlists.

Limitations to recognize:

- IRR data can be incomplete, stale, or inconsistent across registries.
- Authorization checks vary by registry source.
- An AS-SET can include many members, balloon in size, and hold unexpected entries.
- A route object is not cryptographic proof that a live route's origin is valid.

**Never blindly treat every prefix expanded from an AS-SET as authorized** without verifying ownership, scope, and source trust.

### 8.4. Combining Layers to Verify

```text
Customer sends BGP route
           |
           v
Session/neighbor identity & route exchange controls
           |
           v
Prefix allowlist + prefix length + neighbor role
           |
           v
RPKI/ROV + AS_PATH/community/OTC policy (when supported)
           |
           v
Route selection & next-hop reachability
           |
           v
Monitoring and incident response
```

This is a **logical pipeline**; exact execution order and deny behavior depend on the platform. Never assume every router checks RPKI strictly after prefix-lists in diagram order.

## 9. Bogon Filtering, Martian Prefixes, and Default Routes

### 9.1. Prefix Categories Requiring Special Care

On **Internet-facing eBGP sessions**, networks actively reject blocks unsuitable for public routing or inappropriate for that neighbor—such as private, link-local, loopback, documentation, and reserved ranges.

| IPv4/IPv6 Example | General Purpose | Filtering Notes |
|---|---|---|
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | IPv4 private | Never advertise to public Internet by design; **valid inside private networks/VPNs/VRFs**. |
| `127.0.0.0/8` | IPv4 loopback | Not a valid public Internet route. |
| `169.254.0.0/16` | IPv4 link-local | Not for normal inter-network routing. |
| `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` | IPv4 documentation | Examples only; never advertise to Internet. |
| `2001:db8::/32` | IPv6 documentation | Examples only; never advertise to Internet. |
| `fc00::/7` | IPv6 Unique Local Address | Valid in private networks/VRFs; not a public Internet prefix. |
| `fe80::/10` | IPv6 link-local | Never used as an Internet prefix. |
| `0.0.0.0/0`, `::/0` | Default route | May be valid per contract/design; explicitly bound direction and neighbor. |

**Bogon lists are not immutable constants.** Allocation status changes over time; maintain lists from trusted registries and policies while separating **unallocated**, **reserved**, **special-purpose**, and **private** ranges. A private prefix is anomalous from public transit yet completely normal in an enterprise VRF.

### 9.2. Default Routes Can Be Useful When Explicitly Authorized

A customer might intentionally accept `0.0.0.0/0` from its ISP instead of full Internet tables. Conversely, an ISP should **never blindly accept a default route from any customer**, as it can pull traffic into unexpected paths.

When permitting a default route, verify:

- Which neighbors and address families may advertise/receive it.
- Who originates the default route, and whether health/reachability tracking applies.
- Whether multiple default paths, preferences, and failover rules exist.
- Whether backup connectivity holds if the default route disappears.
- Logging and alerting whenever a default unexpectedly appears or vanishes.

## 10. Prefix Filtering in Internal Networks, OSPF, and Redistribution

Prefix filtering is not limited to Internet eBGP. It can restrict routes **between VRFs**, during **redistribution** from static/connected into routing protocols, or at other route import/export boundaries.

### 10.1. Redistribution and Its Risks

Suppose a router has:

```text
Connected:  10.20.10.0/24 (CORP)
Connected:  10.20.20.0/24 (GUEST)
Connected:  10.20.50.0/24 (MGMT)
Static:     0.0.0.0/0     (upstream)
```

Running `redistribute connected` or `redistribute static` without tight policy can leak GUEST, MGMT, or default routes into domains that should never learn them. A route-map/prefix filter at redistribution restricts which prefixes enter the protocol.

**Do not treat an advertised route as proof live traffic is allowed.** A route to MGMT in the RIB widens control-plane reachability while firewalls/ACLs can still block packets; conversely, leaking the wrong route is already a design flaw even if firewalls currently hold.

### 10.2. OSPF Has Crucial Differences

OSPF is a **link-state routing protocol**. Within an area, routers require a consistent link-state database to compute SPF. Consequently, "filtering OSPF routes per neighbor" **does not work like eBGP inbound prefix filtering**.

Depending on platform:

- You may filter routes **entering the local routing table** without stopping an LSA from flooding across the area.
- You may filter **route redistribution** at ASBRs or **summary/inter-area routes** at ABRs per supported mechanics.
- You can use summarization, stub/NSSA areas, and topology design to limit certain routing details.

If the goal is **blocking a prefix from crossing an area/VRF boundary**, target the proper **ABR/ASBR/VRF import/export point**, LSA type, and platform behavior. Never assume OSPF `distribute-list in` stops other neighbors from seeing flooded LSAs.

### 10.3. Controlled VRF Route Leaking

VRFs isolate routing tables. To share services like DNS or monitoring across VRFs, teams use route-target import/export, route policies, and controlled leak mechanics.

A prefix filter at the **import/export boundary** constrains which networks appear across the VRF divide. Yet:

- Route leaking does not permit packets if firewalls block them.
- A firewall rule does not create connectivity if the VRF lacks a route.
- An imported prefix can still fail due to next-hop, priority policy, or RIB/FIB mismatches.

## 11. Prefix Filtering Does Not Replace uRPF and Anti-Spoofing

Some engineers confuse **BGP prefix filtering** with packet source filtering. They solve two distinct problems:

1. BGP prefix filtering asks "should we trust route `X/Y` advertised by this neighbor?"
2. **Source address validation** asks "does a packet arriving on this interface carry a valid **source IP** per topology/policy?"

Anti-IP-spoofing defenses include **source-based ingress ACLs**, **uRPF (Unicast Reverse Path Forwarding)** where suitable, or BCP 38/84 controls. uRPF checks reverse-path/source reachability in strict/loose modes or vendor variants:

- **Strict uRPF** works well where return paths match ingress interfaces, yet risks dropping valid traffic under **asymmetric routing**.
- **Loose uRPF** checks whether any usable route exists toward the source per device rules, offering weaker anti-spoofing guarantees than strict mode.
- **Source ACLs** fit customer edges with well-known IP allocations, requiring maintenance whenever assignments change.

**Never assume strict inbound BGP prefix-lists stop source IP spoofing.** A neighbor can transmit packets with spoofed source IPs on the data plane without ever sending a matching bad BGP route.

## 12. Safe Operations: Changing Filters Without Breaking Connectivity

Editing prefix-lists on edge routers can impact reachability across many systems. With multiple sessions, uncoordinated updates can cause asymmetric paths or drop routes between sites.

### 12.1. Change Workflow

1. **Identify exact neighbor, AS, AFI/SAFI, VRF, and direction** to modify.
2. **Verify authorized prefix source**: owner, contract, IPAM, IRR/ROA, and controlled exceptions.
3. **Read effective current policy**: prefix-lists, route-maps/route-policies, peer-groups, and shadowing rules.
4. **Estimate blast radius:** current route counts, critical prefixes, default route, more-specifics, expected reachability, and dependencies.
5. **Validate in staging/lab** or vendor dry-run/preview tools; never run unfamiliar commands directly in prod.
6. **Deploy with rollback and out-of-band management**; ensure recovery access if the router loses routes to management hosts.
7. **Apply/refresh policy per vendor procedure**, watching route changes and traffic; route-refresh/soft reset behaves differently per platform.
8. **Compare pre/post** received/accepted/advertised prefix sets, RIB/FIB, route counts, and service health.
9. **Monitor post-change** for unexpected routes, BGP flaps, withdrawals, latency, and skewed traffic.
10. **Log audit record**: who changed it, why, ticket, prefix list, timestamp, logs, and rollback outcome if used.

### 12.2. Complementary Safeguards

| Measure | Helps Protect Against | Cannot Replace |
|---|---|---|
| **Prefix allowlist** | Unauthorized received/exported routes | Full AS-path validation and packet source checks |
| **Prefix length policy** | Unintended more-specifics, route explosion | Origin AS authority |
| **RPKI ROV** | Origin-invalid routes per ROA | Origin-valid route leaks |
| **IRR policy** | Cross-referencing carrier/customer-declared prefixes/ASes | Cryptographic proof and continuous ops checks |
| **AS-path/role/community policy** | Path and BGP relationship bounds | Accurate underlying prefix ownership data |
| **Max-prefix** | Sudden abnormal route floods from neighbors | Policy defining which routes are actually valid |
| **BGP session protection** | Rogue/spoofed sessions per design | Correctness of routes sent by a valid peer |
| **uRPF/source ACL** | Data-plane IP spoofing | Control-plane route leaks/hijacks |
| **Monitoring / route collectors** | Detecting odd announcements and reachability faults | Automated inline route rejection policies |

**Max-prefix is not a "cure" for route leaks**: an overly tight cap can tear down sessions or drop valid routes; an overly loose cap misses early warnings. Tune per role, history, and headroom, and verify vendor breach behavior.

## 13. Observing and Verifying Prefix Filtering

### 13.1. Four Distinct Questions

When a prefix is missing from the routing table, separate:

1. **Did the neighbor send the route?**
2. **Did inbound policy accept the route?**
3. **Did BGP pick it as best path, and is the next hop reachable?**
4. **Was the route installed in RIB/FIB and permitted for export to other neighbors?**

Never run a single `show ip route` and conclude the customer isn't advertising the prefix. It may have arrived and been dropped by filters, lost best-path selection, failed next-hop resolution, or lost to another route source.

### 13.2. Common Verification Commands in FRRouting

Examples below follow **FRRouting/vtysh style**; exact command names vary across versions:

```text
show bgp summary
show bgp ipv4 unicast summary
show bgp ipv6 unicast summary

show bgp ipv4 unicast 203.0.113.0/24
show bgp ipv6 unicast 2001:db8:1200::/48

show ip prefix-list
show ipv6 prefix-list
show route-map

show bgp ipv4 unicast neighbors 192.0.2.2 advertised-routes
show ip route
show ipv6 route
```

Viewing **received routes** or policy-rejected routes may require Adj-RIB-In retention, route-refresh, or proper privileges; not every router stores rejected UPDATE originals. Interpret `advertised-routes` alongside active policies and session/AFI-SAFI state.

On Cisco IOS, Junos, IOS XR, Arista EOS, or others, verification goals match even when syntax differs. Consult exact vendor/version docs before editing production.

### 13.3. Sample Evidence Record for a Dropped Prefix

| Field | Illustrative Example |
|---|---|
| Timestamp | `2026-11-28T08:30:00Z` |
| Neighbor | Customer AS65010, `192.0.2.2` |
| AFI/SAFI | IPv4 unicast |
| Prefix | `198.51.100.0/24` |
| Received? | Yes, BGP UPDATE in logs/collector |
| Policy | `RM-CUSTOMER4-IN`, `PL-FROM-CUST-V4` |
| Outcome | Deny — missing from authorized allowlist |
| RPKI state | Unverified, do not infer from prefix-list |
| Impact | Prefix not imported over this session |
| Action | Check owner/contract; contact customer if valid change |

A rejected route **may simply be a valid unrecorded change**, not necessarily malicious activity. Verify evidence sources and approvals instead of blindly adding permits for dropped routes.

### 13.4. BGP Update Telemetry and Monitoring

Useful sources include:

- Router logs/telemetry: session state, route counts, updates/withdrawals, policy counters where supported.
- BGP monitoring/BMP or route collectors at key locations: observed prefixes, pre/post-policy views as available.
- RPKI validation/ROA state from managed validators.
- IRR/route registries and authorization inventories to verify changes.
- Network flow/NDR, DNS, apps, and synthetic monitors to measure **traffic impact**, not route churn alone.

A "route count drop" alert never proves total Internet loss; it may reflect planned withdrawals, aggregation, or switching a neighbor to default-only. Compare against expected state and real impact.

## 14. Troubleshooting: When Filters Block Properly or Wrongly

### 14.1. Customer Announces New Prefix Yet Internet Cannot Reach It

**Symptom:** Customer receives a new prefix or expands; BGP session stays Established, yet provider sees nothing in accepted routes.

**Hypotheses:** Customer isn't originating it, inbound prefix-list lacks updates, prefix length disallowed, RPKI invalid, wrong AFI/SAFI policy, or unreachable next hop.

**Verification:** Check **outbound** on customer, inbound UPDATEs at provider if logged, policy hits, RPKI state, best path, and route table. Update allowlist only after confirming prefix rights and prerequisites; never switch to `permit any`.

### 14.2. Route Leak from Missing Outbound Filter

**Symptom:** Intermediate AS router adds a new ISP, and exports to peers suddenly fill with routes learned from the earlier ISP.

**Hypotheses:** Missing export policy, misapplied peer-group, or route-map permitting the full BGP table.

**Verification:** Check advertised-routes, AS_PATH, communities/role policies, and recent edits. Narrow export scope to contracts, gauge impact, and coordinate with neighbors/IR teams if leaked externally.

### 14.3. Accidentally Blocking a Customer's Default Route

**Symptom:** Customer previously learned default from ISP; after an ISP outbound prefix-list change, customer loses Internet despite BGP staying Established.

**Hypotheses:** `0.0.0.0/0` dropped from export, origination condition unmet, or customer inbound filter blocking default.

**Verification:** ISP outbound policy and advertised-routes, customer received routes, `0.0.0.0/0` in RIB, next-hop reachability. Permit default only per contract with backup/rollback ready.

### 14.4. Route in BGP Table Yet Missing from Routing Table

**Symptom:** `show bgp` displays the route, yet `show ip route` omits it.

**Hypotheses:** Not best path, unreachable next hop, better administrative distance from another protocol, route-install policy, or RIB/FIB limits.

**Verification:** BGP attributes, best path, next hop, route selection, per-VRF tables, hardware forwarding. If inbound prefix-list already permitted the route, stop blindly tweaking the filter.

### 14.5. IPv4 Works, IPv6 Lacks Routes

**Symptom:** Customer IPv4 routes import cleanly while valid IPv6 prefixes vanish post-deploy.

**Hypotheses:** IPv6 unicast AFI/SAFI unactivated, missing IPv6 prefix-list/route-map, IPv6 session down, broken IPv6 next hop, or differing RPKI/length policies.

**Verification:** Neighbor AFI/SAFI, IPv6 prefix-lists, received/accepted/advertised IPv6 routes, ICMPv6 reachability, and topology next hops. Never assume IPv4 permits cover IPv6.

### 14.6. More-Specific Route Vanishes on Certain Networks

**Symptom:** `/24` remains reachable while traffic-engineering `/25` appears at only a few route collectors.

**Hypotheses:** Peers/providers filtering overly specific routes, `le` rules, max-prefix, ROA `maxLength`, or stale IRR.

**Verification:** Check per-neighbor decisions, RPKI origin validation, prefix-length policies, and multiple collectors. One upstream accepting `/25` never proves the entire Internet sees it.

### 14.7. OSPF Route Stays in LSDB Despite Filtering

**Symptom:** Router has a distribute-list configured, yet matching LSAs still appear on devices in the same area.

**Explanation:** OSPF maintains its link-state database via flooding; local routing-table filtering does not necessarily block LSA distribution. Clarify whether the goal is **skipping local route install** or **blocking propagation across ABRs/ASBRs**, then pick the proper feature/point.

### 14.8. Summary Table

| Symptom | What to Check | Pitfall to Avoid |
|---|---|---|
| Neighbor Established, no routes seen | Received routes, import filter, AFI/SAFI, origin | BGP Established never proves routes were received. |
| Route received yet not accepted | Prefix-list/route-map, length policy, ROV | Never allow-all without verifying rights. |
| Route accepted yet missing from FIB | Best path, next hop, VRF, RIB install | Don't blame prefix-lists for every reachability fault. |
| Prefix exported to wrong peer | Export policy, peer-group, community/role | Import filters never fix bad exports. |
| Only IPv6 fails | IPv6 AFI/SAFI, next hop, IPv6 prefix filter | IPv4 policies do not protect IPv6. |
| Collector misses more-specific | Remote policy, maxLength, long-prefix filtering | One collector never represents the whole Internet. |
| Internet lost after policy edit | Default route, route counts, next hops, traffic paths | Keep rollback and out-of-band access during edits. |

## 15. Lab Testing and Rollout

### 15.1. Exercise Topology

Three simulated lab routers:

```text
R1 / Customer AS65010
       |
       | eBGP (IPv4 and/or IPv6)
       |
R2 / Provider AS65000
       |
       | eBGP
       |
R3 / Transit AS65020
```

Goal: make R2 **import only the authorized prefix from R1**, blocking R1 from passing a default route or unauthorized prefixes. This runs strictly on authorized/simulated routers—**never announce documentation ranges to the live Internet**.

### 15.2. Test Cases with Explicit Expectations

| Case | Route Advertised by R1 | R2 Expectation |
|---|---|---|
| Positive test | `203.0.113.0/24` | Permit, then evaluate BGP best-path/next-hop. |
| Unexpected prefix | `198.51.100.0/24` | Deny inbound per allowlist. |
| Default route | `0.0.0.0/0` | Deny inbound on customer session. |
| Unexpected more-specific | `203.0.113.128/25` | Deny if policy allows exact `/24` only. |
| IPv6 positive test | `2001:db8:1200::/48` | Permit once IPv6 AFI/SAFI and filter are active. |
| IPv6 unexpected | `2001:db8:1201::/48` | Deny per IPv6 allowlist. |

Prove that **unauthorized routes never become accepted routes on R2 over the test session**, while authorized prefixes continue through BGP processing. Permitting a route still does not prove endpoint traffic succeeds.

### 15.3. Safe Verification Sequence

1. Confirm topology, ASNs, link addresses, AFI/SAFI, and neighbor reachability.
2. Record initial BGP state and received/accepted/advertised routes before enabling filters.
3. Configure exact prefix-lists/route-maps on R2, verifying order and implicit deny.
4. Attach `in` policies to the right neighbor and address family; apply per vendor procedure.
5. Originate each test prefix from R1 **in lab**; check expected permit/deny on R2.
6. Check outbound policy from R2 to R3; allow only routes authorized by role.
7. Compare BGP best path, route tables, next hops; run reachability checks if data-plane lab exists.
8. Test an approved prefix addition: update allowlist and watch convergence.
9. Restore baseline state, save results, and refine the runbook.

### 15.4. Report Template

```text
Test case: BGP customer import filter
Observed router: R2 / AS65000
Neighbor: R1 / AS65010
Address family: IPv4 unicast
Filter: PL-FROM-CUST-V4 via RM-CUSTOMER4-IN in

Expected permitted: 203.0.113.0/24
Expected rejected : 198.51.100.0/24, 0.0.0.0/0, 203.0.113.128/25

Evidence:
  - Before/after BGP route observations
  - Prefix-list/route-map configuration
  - Relevant policy counters/logs where supported
  - Route RIB/FIB and next-hop information for permitted route

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
```

If unable to directly observe rejected routes, record **INCONCLUSIVE** for the unverified portion rather than falsely marking a pass.

## 16. Interview Scenarios and Reasoning

**Q1.** A prefix-list contains only `permit 10.20.0.0/16`. Does route `10.20.10.0/24` match?

**Hint:** Not under standard exact prefix-list matching. To allow `/24` inside `/16`, use `ge 24 le 24` or explicitly list authorized `/24` prefixes.

**Q2.** What is the difference between `deny 0.0.0.0/0` and `deny 0.0.0.0/0 le 32` in an IPv4 prefix-list?

**Hint:** The first denies only the **exact default prefix**; the second matches and denies all IPv4 prefixes. This is route-prefix matching, not a packet firewall rule.

**Q3.** Why should an ISP enforce an inbound prefix filter on a customer while still asking the customer to run an outbound filter?

**Hint:** Defense in depth. The customer avoids leaking routes proactively, and the ISP never blindly trusts advertisements. Each controls its own side, reducing misconfigurations and bad data.

**Q4.** RPKI scores a route `Valid`. Can you be sure it is not a route leak?

**Hint:** No. ROV validates **origin AS/prefix length** per ROA, not the full AS_PATH or neighbor relationships. Export policies and leak-prevention controls remain necessary.

**Q5.** The router permitted a customer's route, yet it's missing from the FIB. Where do you investigate?

**Hint:** BGP best-path, next-hop reachability, RIB selection, routes from other protocols, VRFs, and FIB install—never assume the prefix-list blocked it.

**Q6.** An app in a guest VLAN is blocked from reaching the database. Did BGP prefix filtering protect the app?

**Hint:** Likely an ACL/firewall/network policy blocked packets. Prefix filtering controls **routes**, not app authentication or TCP port filtering. Identify the real enforcement point.

**Q7.** Does blocking IPv4 `0.0.0.0/0 le 32` on BGP import protect IPv6?

**Hint:** No. IPv6 needs separate prefix-lists and policies under its own address family.

**Q8.** Why doesn't an OSPF prefix-list automatically prevent LSAs from flooding inside an area?

**Hint:** OSPF is link-state; local RIB filtering may affect only route installation while the LSDB continues flooding. To curb inter-area/external spread, configure the proper ABR/ASBR/redistribution controls per implementation.

**Q9.** Can uRPF replace BGP import filters?

**Hint:** No. uRPF validates **data-plane packet source IPs** against reverse paths/policy; BGP import filters inspect control-plane route advertisements.

**Q10.** A customer wants to announce a `/25` onto the Internet, yet their ROA covers only `/24`. What should you do?

**Hint:** Verify prefix authority, upstream/Internet more-specific acceptance, RPKI maxLength, and IRR/policies. Never simply relax to `le 32`; update authorization records and re-verify reachability post-deploy.

## 17. Prefix Filtering Checklist in Routing Security

- [ ] Identified router/VRF, neighbor, remote AS, AFI/SAFI, and `in`/`out` policy direction.
- [ ] Authorized prefix source list has owners, evidence, update dates, and approval workflow.
- [ ] Prefix-lists use exact match where appropriate; `ge`/`le` keep minimal bounds needed.
- [ ] Exact `0.0.0.0/0` is never confused with catch-all `0.0.0.0/0 le 32`, same for IPv6.
- [ ] Inbound import filters apply on relevant relationships, especially customer-facing sessions.
- [ ] Outbound export filters enforce customer/provider/peer roles without accidental transit.
- [ ] Default routes, aggregation, and more-specifics follow agreed controls.
- [ ] IPv4 and IPv6 are protected by separate policies matching active address families.
- [ ] Bogon/special-use prefix policies match public vs private context; kept current and never applied blindly to internal VPNs/VRFs.
- [ ] RPKI/ROV, IRR, AS-path/community, and BGP role/OTC evaluated where supported.
- [ ] Monitoring tracks route counts/max-prefix, session health, updates/withdrawals, and anomalies.
- [ ] Accepted/advertised prefixes, BGP best path, RIB/FIB, and next hops are checked; never equate permitted route with reachability.
- [ ] Clearly distinguish routing prefix filtering from source-address validation, uRPF, and firewalls/ACLs.
- [ ] For OSPF, redistribution, and VRFs, filters sit at proper ABR/ASBR/import-export boundaries rather than assuming eBGP behavior.
- [ ] Changes undergo review, staged rollout, out-of-band mgmt safety, pre/post checks, and rollback.
- [ ] Lab tests cover valid routes, unauthorized routes, default routes, more-specifics, and IPv6.
- [ ] Logs/alerts correlate with infrastructure edits, IPAM, RPKI, and service metrics for triage.

**Remember:** **prefix filtering governs trust in routing information**: a router should learn and advertise **only prefixes a neighbor is authorized to exchange**, at matching prefix lengths and per network relationships. It reduces route leaks, prefix hijacks, and operator mistakes, yet is never a standalone solution. Secure routing architectures coordinate **import/export policies, origin validation, BGP session protection, monitoring, packet source validation, segmentation, and firewalls**, always verifying results across both control plane and data plane.
