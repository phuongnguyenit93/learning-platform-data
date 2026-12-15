# RPKI: Validating Prefix Announcement Authority in BGP Routing

## 1. What Is RPKI and Why Is It Needed?

**Resource Public Key Infrastructure (RPKI)** is a public-key infrastructure used to issue and verify digitally signed attestations tied to **Internet number resource usage rights**, primarily IP address blocks and Autonomous System Numbers (**ASNs**). A primary RPKI application in Internet routing is creating and verifying **Route Origin Authorizations (ROAs)**: attesting which AS is authorized by the IP resource holder to **originate a BGP prefix**.

RPKI belongs to the **Routing security** chapter of **SECURITY_NETWORK_SECURITY**. It complements layered defenses including network segmentation, firewalls, VPNs, IDS/IPS, DNS security, traffic monitoring, and secure network architecture. While those layers control connectivity or traffic within networks, RPKI addresses one question in **inter-domain Internet routing**: *Does announcing a BGP prefix with this origin ASN match a verified authorization?*

**Scenario:** an organization holds an IP prefix and designates carrier AS64496 to announce it to the Internet. If another AS unexpectedly originates the same prefix claiming itself as the origin, networks performing **Route Origin Validation (ROV)** can flag that announcement as **RPKI Invalid**, provided a covering ROA exists and validation data is current. Receiving networks can then reject or deprioritize the invalid route per operational policy.

RPKI **does not guarantee** every route on the Internet is protected, does not certify the entire AS_PATH, and does not replace router-hardening defenses against attacks. Distinguish **resource allocation**, **origin authorization**, **origin validation**, and **BGP route-selection decisions**.

### Learning Objectives

After this lesson, you can:

1. Describe the relationship among prefixes, origin ASNs, BGP, and route-hijack risk.
2. Explain trust anchors, resource certificates, ROAs, VRPs, validators, RTR, and ROV.
3. Classify routes as **Valid**, **Invalid**, or **NotFound** using prefix/ASN/maxLength rules.
4. Design safe ROAs for single-homed, multihomed, and provider-migration networks.
5. Separate RPKI validation states from router allow/reject policies.
6. Propose rollout plans, validator redundancy, change controls, logging, and handling faulty ROAs.
7. Identify RPKI limits and how to pair it with prefix filtering, IRR, BGP policies, and complementary defenses.

## 2. BGP Origins and Routing Risks

**BGP (Border Gateway Protocol)** is the inter-domain routing protocol Autonomous Systems use to exchange IP prefix reachability. A BGP announcement typically includes an **NLRI/prefix** and attributes, among them **AS_PATH**. During origin validation, the system extracts the **origin ASN** following BGP rules and applicable standards.

Illustrative example:

~~~text
Prefix:        203.0.113.0/24
Origin ASN:    AS64496
AS_PATH:       64497 64496  (illustrated from a peer's view)

Meaning: this route represents prefix 203.0.113.0/24
originated by AS64496, then traversing AS64497.
~~~

AS64496 and AS64497 are **documentation ASNs** under RFC 5398. Prefix 203.0.113.0/24 is **TEST-NET-3** under RFC 5737. Examples are never meant to describe routes usable on the live public Internet.

### 2.1. Selected Risk Scenarios

| Scenario | What Happens? | How Does RPKI Origin Validation Help? |
| --- | --- | --- |
| **Origin hijack** | An unauthorized AS announces a prefix with its own origin | Can be marked Invalid if a covering ROA/VRP exists and mismatches |
| **More-specific hijack** | Another AS announces a more-specific subnet to attract traffic via longest-prefix match | Can be Invalid if covered by a ROA whose origin/maxLength forbids it |
| **Owner's own operational mistake** | Legitimate AS announces prefix with wrong origin vs ROA or longer than maxLength | Also turns Invalid: signatures cannot tell mistakes from malice |
| **Route leak** | A network propagates a route to a peer/carrier violating policy relationships | RPKI origin validation **does not directly verify route propagation paths** |
| **Forged AS_PATH with valid origin** | Announcement fakes intermediate path while preserving ROA-valid origin | ROV may still evaluate origin Valid; requires path protections/extra filters |
| **Announcing prefix without ROA** | No matching origin authorization exists in validation dataset | Typically **NotFound**; does not inherently mean an attack |

RPKI is particularly helpful against certain **origin hijacks**, yet cannot eliminate every mechanism that shifts traffic paths. A route **Valid** per ROA can still be manipulated in dimensions outside origin validation.

### 2.2. Longest-Prefix Match and More-Specifics

In IP forwarding, routers usually prefer the **most specific prefix** when multiple routes match a destination IP. Thus, announcing a more-specific can alter traffic direction even while the aggregate remains announced.

Still, an RPKI-Invalid more-specific does not automatically propagate across the Internet. Prefix filters, carrier prefix-length caps, and BGP propagation rules **operate independently** of RPKI outcomes. For example, an IPv4 /25 prefix is commonly filtered by carriers under length policies, yet remains useful in labs to **illustrate maxLength logic**.

## 3. RPKI Architecture: From Resource Rights to Routers

RPKI relies on certificate chains and signed objects proving an organization holds authority over allocated IP/ASN resources. Typically, Internet registries such as **RIRs** operate trust anchors and infrastructure for their resource regions; resource holders create ROAs through authorized services/mechanisms.

~~~mermaid
flowchart TD
    TA[Trust anchor / TAL] --> CERT[Resource certificate chain]
    CERT --> ROA[Signed ROA: prefix / origin ASN / maxLength]
    ROA --> PUB[RPKI publication repository<br/>RRDP or rsync]
    PUB --> VAL[RPKI relying-party validator]
    VAL --> VRP[Validated ROA Payloads - VRPs]
    VRP --> RTR[Cache-to-router / RTR]
    RTR --> ROUTER[BGP router running ROV]
    BGP[BGP update from peer] --> ROUTER
    ROUTER --> POLICY[Import policy / best path]
~~~

This diagram separates **signature verification** from **routing-policy enforcement**. A router running ROV normally does not fetch certificates and ROAs directly from the Internet; it receives **validator-verified VRPs** over a supported delivery protocol or mechanism.

### 3.1. Trust Anchor and TAL

A **Trust anchor** is the root of trust starting RPKI certificate-chain verification. A **Trust Anchor Locator (TAL)** tells relying parties where and how to identify the corresponding root key/anchor. Validators require managed, current, source-verified TAL lists.

Never equate a trust anchor with a "firewall IP allowlist." Trust anchors pertain to **verifying signatures and number-resource authority**, not network access ACLs.

### 3.2. Resource Certificate

An RPKI resource certificate binds a public key to an **authorized set of IP prefixes and/or ASNs**. Certificate chains let validators verify the ROA signer held authority over declared resources, respecting validity dates and constraints.

A valid certificate provides only part of the proof; validators must also check expiration, revocation, object syntax, publication manifests, and consistency.

### 3.3. ROA — Route Origin Authorization

A **ROA** is a digitally signed object attesting that an **origin ASN** is authorized to originate one or more prefixes up to corresponding maximum prefix lengths. For each prefix, **maxLength** bounds how specific a route may be to still satisfy length matching.

An illustrative ROA entry might look like:

~~~yaml
# Illustrates meaning of a ROA entry, NOT signed RPKI object syntax.
origin_asn: AS64496
prefix: 203.0.113.0/24
max_length: 24
~~~

Real ROAs follow RPKI binary structures and signatures; this YAML **merely explains semantics** and cannot be fed directly to a router as authorization.

### 3.4. VRP — Validated ROA Payload

After verifying trust chains and ROAs, validators emit **Validated ROA Payloads (VRPs)** used by routers for origin validation. Each VRP represents a tuple equivalent to:

~~~text
VRP = (IP prefix, maxLength, origin ASN)
Ex:  (203.0.113.0/24, 24, AS64496)
~~~

**Distinction:** a ROA is a **signed object** inside RPKI repositories; a VRP is the **validator-verified payload** routers match against BGP updates. Admins should never equate a manually typed VRP list with authentic RPKI cryptographic verification.

### 3.5. Repositories, RRDP, and rsync

RPKI objects publish through repository infrastructure. Validators pull data via supported protocols like **RPKI Repository Delta Protocol (RRDP)** or **rsync**, verify certificates, ROAs, revocations, and object validity, and produce fresh VRP sets.

Repository fetch failures can leave VRP sets **stale or incomplete** if sources are mishandled. Monitor sync status, data age, and validation warnings rather than watching only the router-to-validator link.

### 3.6. RTR and ROV

**RPKI-to-Router (RTR)** delivers verified VRPs from validator/cache to routers. **Route Origin Validation (ROV)** is the router's evaluation of BGP route origins against VRPs.

RTR **does not replace cryptographic verification at the validator**. Protect the validator–router channel via management networks/ACLs and implementation-appropriate security, and alert on stale router caches. Routers still use their own **BGP import policies** to accept, reject, or deprioritize routes.

## 4. Rules for Valid, Invalid, and NotFound

Suppose a router validates a route with **prefix P** and **origin ASN A** against a valid VRP set.

A VRP **covers** the route if:

1. Route and VRP share the **same address family** (IPv4 or IPv6).
2. Route prefix is **equal to or more specific than** (wholly contained within) the VRP's prefix.

Classification then follows:

| State | Condition |
| --- | --- |
| **Valid** | **At least one covering VRP** has a **matching origin ASN** and **route length ≤ VRP maxLength** |
| **Invalid** | **At least one covering VRP exists**, yet **none** permits both the route's origin ASN and prefix length |
| **NotFound** | **No VRP covers** the route in the active dataset |

NotFound may appear as **Unknown** or **Not Validated** depending on tooling. Always distinguish it from **Invalid**. NotFound **does not automatically mean a bad route**; it merely lacks origin authorization data in the validator-supplied VRP set.

### 4.1. Example Table Against a Single VRP

Assume the lab VRP set **contains only**:

~~~text
Prefix = 203.0.113.0/24
MaxLength = 24
Authorized origin = AS64496
~~~

| Evaluated BGP Route | Origin ASN | State | Reason |
| --- | --- | --- | --- |
| 203.0.113.0/24 | AS64496 | **Valid** | ASN matches and /24 does not exceed maxLength 24 |
| 203.0.113.0/24 | AS64497 | **Invalid** | Prefix covered by VRP, yet origin ASN differs |
| 203.0.113.0/25 | AS64496 | **Invalid** | Origin matches, yet /25 is longer than maxLength 24 |
| 203.0.113.128/25 | AS64497 | **Invalid** | Wrong ASN and exceeds maxLength |
| 198.51.100.0/24 | AS64497 | **NotFound** | No VRP covers this prefix |
| 203.0.112.0/23 | AS64496 | **NotFound** | /23 is broader than /24 VRP, so not covered |

The /25 and /23 rows serve to **teach validation logic**, not recommend announcing those lengths to the public Internet. Other prefix policies may filter them regardless of RPKI state.

### 4.2. A Prefix Can Have Multiple Valid VRPs

Sometimes a prefix must originate from **multiple legitimate origin ASNs** in multi-provider setups or migrations. Multiple ROAs/VRPs may cover the same or overlapping prefixes.

Suppose we add VRP:

~~~text
(203.0.113.0/24, maxLength 24, AS64497)
~~~

Then **203.0.113.0/24 origin AS64497** becomes **Valid** in this illustrative set, because **at least one VRP** covers and authorizes it. Another mismatching VRP **does not make a route Invalid** as long as a valid matching VRP exists.

Never assume every multi-homed architecture needs multiple origin ASNs. A network can advertise across multiple upstreams using **a single origin ASN**. ROAs must reflect **actual BGP origin ASNs**, not every transit carrier ASN in AS_PATH.

### 4.3. maxLength and the Risk of Overly Wide Ranges

Consider a ROA for **203.0.113.0/24, AS64496**:

| maxLength | Lengths Matching Same Origin (within /24) | Trade-Off |
| --- | --- | --- |
| **24** | /24 only | Tightest if announcing only the /24 aggregate |
| **25** | /24 or /25 | Permits /25 more-specifics even if unneeded |
| **32** | /24 through /32 | Vastly widens origin authorization for subprefixes |

Choose the **smallest maxLength covering legitimate BGP announcements**, and consider dedicated ROAs for prefixes actually originated. Wide maxLength expands routes scoring Valid if an adversary can announce with a **matching origin ASN** along an unauthorized path, since RPKI **does not** verify the entire AS_PATH.

Never set maxLength to /32 (IPv4) or /128 (IPv6) as a blanket habit. Prefix sizes and policies require approval from the routing team.

## 5. Conceptual Origin Validation Algorithm

An intuitive way to express ROV:

~~~text
input:
    route = (prefix_P, origin_ASN_A)
    vrps = validator-verified VRP set

covering = [
    v in vrps
    where v.address_family == route.address_family
      and route.prefix is inside v.prefix
]

if covering is empty:
    return NOT_FOUND

for each v in covering:
    if route.origin_ASN == v.origin_ASN
       and route.prefix_length <= v.maxLength:
        return VALID

return INVALID
~~~

This is **educational pseudocode**; it omits BGP origin-AS extraction edge cases, AS_SETs, partial updates, cache consistency, and parsing errors. Production routers and validators must follow RFCs and mature software. Never build a production ROV engine from this snippet.

### 5.1. Common Matching Misunderstandings

- **Prefix with no ROA** outside all relevant VRPs: **NotFound**, not Invalid.
- **Matching origin ASN** yet route more specific than maxLength: **Invalid**.
- **Prefix covered by VRP** yet wrong origin ASN: **Invalid**, even if that ASN is a real transit provider.
- **Multiple VRPs**, where one permits completely: **Valid**.
- **Route broader than VRP** (not a subnet of the VRP): generally **not covered** by that VRP.
- **RPKI Invalid** does not prove malicious intent; a faulty ROA also yields Invalid.
- **RPKI Valid** does not guarantee traffic takes a safe path or that the destination app is secure.

## 6. ROV and BGP Route Acceptance/Selection

Origin validation and **routing policy** are distinct steps. Routers use RPKI state as one condition inside import policy while still evaluating route-policies, prefix-lists, AS_PATH, local preference, peer relationships, and other BGP attributes.

~~~mermaid
flowchart TD
    B[BGP update received from peer] --> F[Baseline policy: peer/prefix/AS path]
    F --> R[Check origin against VRPs]
    R --> S{RPKI state}
    S -->|Invalid| D[Typically reject per tested policy]
    S -->|Valid| N[Continue route-policy and best-path checks]
    S -->|NotFound| U[Handle per policy; do not assume attack]
    N --> T[Consider route installation / further export]
    U --> T
~~~

This flowchart depicts **policy design**, not a rigid execution order across all routers or every BGP step. Software and configs determine exact evaluation order.

### 6.1. Should All Invalids Be Dropped?

**Reject Invalid** is the standard defensive policy once ROV is mature, cutting acceptance of wrong-origin routes. However:

- An organization **publishing a faulty ROA** can make valid routes turn Invalid and get dropped by peers.
- Enable enforcement only after checking **VRP sources, peer scope, ROA accuracy for owned prefixes, validator redundancy, telemetry, and rollback**.
- Never reflexively treat "drop NotFound like Invalid": NotFound simply indicates no covering VRP exists yet.
- Behavior when validators disconnect or expire is a **separate policy decision**, never equivalent to classifying routes Invalid.

### 6.2. Valid Does Not Mandate Route Selection

Two routes for the same prefix can both be Valid while traversing different AS paths. BGP still runs policy and best-path selection. Routes failing prefix-lists, violating peering roles, or carrying bad AS_PATHs can still be dropped despite Valid origins.

### 6.3. RPKI Supports—Never Replaces—Peering Policy

RPKI neither verifies every AS_PATH hop nor validates commercial transit/customer/peer roles. Pair it with:

1. **Prefix filters** matching customer/peer authorized ranges.
2. **AS-PATH policies** and peering-relationship enforcement.
3. **Max-prefix limits** and spike alerts.
4. **IRR-based filtering** where reliable and appropriate.
5. **BGP session security** and management-plane hardening.
6. **ROV** as an added signal of prefix origin authority.

## 7. Designing Safe ROAs for Organizational Resources

RPKI validates accurately only when **ROAs mirror genuinely authorized BGP routes**. Creating, editing, and deleting ROAs must be governed as critical routing changes, never harmless documentation edits.

### 7.1. Pre-Publication ROA Inventory

For each manageable prefix, confirm:

| Property | Question to Answer |
| --- | --- |
| Resource authority | Which org holds RPKI certificate rights over the prefix? |
| Prefix length | Are announcements /24, /48, or specific subprefixes? |
| Origin ASN | Which ASNs **sit at the origin** of current and planned BGP announcements? |
| Providers/upstreams | Which carriers carry traffic? Do they alter origin ASN or just path? |
| Multihoming/anycast | Are multiple origin ASNs genuinely authorized for the prefix? |
| maxLength | Are more-specifics needed, and down to what exact length? |
| Lifecycle | When does a new origin start, and when is the old one retired? |
| Owner/approvals | Who approves changes, edits/deletes ROAs, and monitors alerts? |

**Never publish ROAs for every upstream AS** merely because they appear in AS_PATH. If your org uses **AS64496 as origin** and AS64497 only transits traffic, a ROA for AS64496 suffices. Another ASN gets a ROA only if **it actually acts as an authorized origin**.

### 7.2. Single-Origin

Suppose an org plans to announce solely:

~~~text
BGP origin: AS64496
IPv4 prefix: 203.0.113.0/24
No more-specific announcements
~~~

A clean authorization is:

~~~text
ROA: 203.0.113.0/24, origin AS64496, maxLength 24
~~~

Exact /24 from AS64496 evaluates Valid. Another AS announcing it scores Invalid; accidentally announcing /25 from AS64496 also scores Invalid under this VRP.

### 7.3. Multihoming, Anycast, and Multiple Origins

A prefix served from multiple datacenters or carriers can still keep **one origin ASN**, requiring no extra ROAs.

If architecture **genuinely permits multiple origin ASNs** (such as operator handoffs or approved multi-origin setups), multiple authorizations may apply:

~~~text
203.0.113.0/24, maxLength 24, origin AS64496
203.0.113.0/24, maxLength 24, origin AS64497
~~~

With both VRPs active, both origins score Valid. Yet adding origins **broadens ROV acceptance**, requiring clear ownership, justification, and scheduled retirement once unused.

### 7.4. Changing Providers or Migrating Origin ASNs

A dangerous mistake is switching BGP origination to a new ASN **before** validators hold ROAs authorizing it.

Controlled conceptual workflow:

1. Inventory current prefixes and active origin ASNs per link/peer.
2. Publish the ROA for the **new origin** alongside the old ROA if transition needs overlap.
3. Wait for publication, validator updates, and verify new VRPs **are genuinely visible** at target checkpoints.
4. Check IRR/prefix/BGP policies and maxLength across peers—not RPKI alone.
5. Shift BGP origination under change control, monitoring reachability and route state from multiple vantage points.
6. Once the old origin is completely retired, revoke the old ROA per procedure and keep monitoring.

There is no guaranteed fixed wait time for every Internet validator to sync. Repositories, polling intervals, and caches vary. Step 3 must rely on **direct observation**, never guessing a few minutes.

### 7.5. Overly Wide maxLength vs Missing ROAs

Two distinct errors with different fallout:

- **ROA missing valid origin/prefix:** routes turn **Invalid** if another covering VRP exists and mismatches, causing ROV-enforcing networks to drop reachability.
- **ROA maxLength too wide:** subprefixes with an allowed origin score Valid even when unintended, weakening origin scoping.

A prefix lacking any ROA **does not make routes Invalid**; absent a covering VRP, they score NotFound. Distinguish **coverage** from **accuracy of existing authorizations**.

### 7.6. Access Control and Key Governance

Because ROAs dictate whether external networks accept routes:

- Protect RPKI portal accounts with strong MFA and least privilege.
- Enforce two-person approval for critical prefix, origin ASN, and maxLength edits.
- Audit who created/edited/deleted ROAs, timestamps, tickets, and verification outputs.
- Protect keys/certificates per RPKI hosting model; never leak secrets.
- Test before and after edits, especially during ASN migrations or mergers.

RPKI runs either via RIR-hosted services or delegated CAs operated by resource holders. Exact signing/publication steps **depend on deployment model**; never embed private keys or admin tokens in scripts or training docs.

## 8. Operating Relying-Party Validators and RTR Caches

### 8.1. Continuous Components

A network enforcing ROV typically runs:

1. **Validator** fetching repositories, checking signatures/ROAs, and producing VRPs.
2. **Cache/RTR service** serving VRPs to routers (combined or separated from validator).
3. **BGP routers** ingesting VRPs and applying policy.
4. **Monitoring** tracking data age, sync errors, RTR sessions, and route-state distributions.

### 8.2. Availability and Redundancy

Critical networks should deploy **multiple independent validators/caches** to avoid single points of failure. Depending on platform, routers connect to multiple caches with priority or failover.

However, two validators sharing the same bad config, dead upstream path, or broken TAL **do not deliver true independent redundancy**. Monitor:

- RRDP/rsync connectivity, DNS, and system clocks.
- Trust anchors/TALs and update policies.
- Disk capacity, CPU/RAM, queues, and refresh intervals.
- Router–cache network security, addressing, and ACLs.
- Software versions and validation data changes.

### 8.3. Faulty Data, Stale Data, and Route States

A disconnected router cache, a validator failing repository sync, an expired ROA, and an **RPKI Invalid** route are **four distinct scenarios**.

| Symptom | Nature | Investigation Path |
| --- | --- | --- |
| RTR session down | Router cannot communicate with cache | Mgmt connectivity, ports, ACLs, cache daemon, router logs |
| Stale VRP cache | Validator/cache not refreshing per schedule | RRDP/rsync, trust chain, clocks, sync state |
| Cert/ROA fails validation | Signed object failed validator checks | Validation error, expiry/revocation, repository |
| Route Invalid vs current VRPs | Origin ASN or maxLength violates covering VRP | ROA, live origin AS, prefix length, cache data |
| Route NotFound | No covering VRP in active dataset | Check coverage, data quality, prefix holder |

**Fail policy during RPKI data loss** must reflect risk appetite and resilience. Turning all routes Invalid on cache loss risks major outages; treating all routes Valid indefinitely leaves gaps. Always verify exact router/version behavior on RTR drop or cache expiry and drill recovery.

### 8.4. RTR Feeds Routers—It Is Not Internet BGP

RTR transports VRPs from cache to router; it is **not** an inter-AS routing protocol. An active RTR session also never proves the router is rejecting Invalids; inspect **router VRP tables and actual BGP import decisions**.

## 9. Steps to Deploy ROV on Production Networks

### Step 1 — Inventory BGP and Resources

List your ASN, IPv4/IPv6 prefixes, upstreams/peers, active origin ASNs, subprefix announcements, and upcoming shifts. Reconcile resource rights, live observed routes, and existing ROAs.

### Step 2 — Assess ROA Coverage and Accuracy

For each prefix to protect, check:

- Does a covering VRP exist?
- Does the origin ASN match BGP announcements?
- Does maxLength cover valid lengths cleanly?
- Do stale ROAs remain for retired ASNs?
- Are unexpected Valid, Invalid, or NotFound states appearing?

**Fix ROA mistakes affecting your own network first** before turning on wide Invalid rejection.

### Step 3 — Deploy Validators/Caches

Pick validators supporting signature verification and repository updates; configure trusted TALs, NTP, logging, and redundancy. Never pull unverified VRP lists from untrusted sources and treat them as authoritative.

### Step 4 — Connect Routers in Observation Mode

Establish RTR per vendor docs and **verify VRP counts, session states, and data age**. Initially tag/log Valid/Invalid/NotFound metrics without bulk drops until tested.

### Step 5 — Reconcile Real Invalid Routes

Categorize Invalids:

- ROA mistakes on your own resources.
- Verified customer/partner origin or more-specific errors.
- Anomalous routes suggesting hijacks or external typos.
- Cache/validator/parser discrepancies.

Many Invalid routes stem from benign operational typos, yet that **never** justifies passing all Invalids blindly. Verify data, contact owners, and enforce policies aware of real impact.

### Step 6 — Pilot Enforcement in Scoped Rollout

Once policy and data prove reliable, test Invalid rejection on selected routers/peers with rollback ready; watch dropped counts, app reachability, and routing tables. Separate **BGP policy drops** from DNS, firewall, or app faults.

### Step 7 — Expand and Monitor Post-Rollout

Roll out across peer/edge groups under change control; monitor critical prefixes, Valid/Invalid/NotFound counts, and cache failover. Periodically drill validator disconnects and origin changes with fresh ROAs.

### Step 8 — Embed ROA Governance in Change Management

Any edit involving:

- Announced prefixes or subprefixes.
- Origin ASNs, mergers, migrations, anycast, multihoming.
- IP/ASN rights or ROA hosting providers.
- BGP import policies or validator/caches.

must include an **RPKI impact check** in runbooks and tickets. Never let routing and ROA teams change independently without syncing schedules.

## 10. Relationship to Other BGP Protections

| Mechanism | Objective | Replaces RPKI Origin Validation? |
| --- | --- | --- |
| **RPKI ROA + ROV** | Verifies origin ASN authorized by resource holder for prefix/length | Subject of this lesson |
| **Per-peer prefix-lists** | Limits prefixes a peer may announce | No; different data source and enforcement point |
| **IRR-based filters** | Uses registry records to build prefix/ASN filters | No; data accuracy and verification differ from RPKI |
| **AS_PATH filtering** | Blocks AS_PATH patterns violating policy | No; ROAs do not validate full AS_PATH |
| **Max-prefix** | Caps route count from a peer | No; does not check prefix origin rights |
| **BGP session auth / TCP hardening** | Protects session between two neighbors against certain attacks | No; does not certify global origin ASN rights |
| **BGPsec** | Cryptographically verifies AS-path hops where supported | Different goal and deployment prerequisites; not implied by ROV |
| **ASPA** | Provider-AS authorization aiding path/leak checks | Complements ROV; depends on standards and adoption |
| **BGP route monitoring** | Alerts on origin, prefix, and path anomalies | Provides visibility; does not enforce inline drops |
| **DNSSEC** | Authenticates DNS records within DNSSEC trust chains | Protects a different layer; never checks BGP origins |

**Regarding BGP session protection**, techniques like neighbor auth, TTL security, TCP port filtering, prefix limits, and CoPP mitigate session/control-plane threats—they **never prove** prefix origin authorization.

### 10.1. RPKI Does Not Stop All Route Leaks

If a carrier re-advertises a route to an improper peer while leaving the legitimate origin ASN intact, origin validation can still score **Valid** despite policy-violating propagation. Stopping route leaks demands **AS relationship, export/import direction, and path rules**, backed by multi-vantage monitoring.

### 10.2. RPKI Does Not Authenticate Application Content

A Valid origin ASN never proves servers inside that prefix are patched, DNS is unpoisoned, or HTTPS apps are safe. Firewalls, VPNs, IDS/IPS, WAFs, DNS security, and user authentication remain indispensable.

### 10.3. Hardening RPKI as Critical Control Infrastructure

Validators/caches and ROA portals influence routing decisions. Therefore:

- Place validators/caches in management zones with strict ACLs and logging.
- Restrict who edits ROAs, TALs, and ROV policies.
- Maintain NTP sync, config integrity, and patches.
- Keep config backups and decision audit trails.
- Monitor internal flows among routers, validators, management tools, and repositories.

This connects **routing security** directly to segmentation, firewalls, and IAM across **SECURITY_NETWORK_SECURITY**.

## 11. Monitoring RPKI and Measuring Protection Effectiveness

RPKI is never "set and forget." Resource holdings, ROAs, announcements, and validator–router sessions evolve constantly. Monitoring must track **validation state**, **data trustworthiness**, and **routing/service impact**.

### 11.1. Key Metrics

| Category | Metrics / Signals | Meaning |
| --- | --- | --- |
| Validator health | Last successful sync, repo errors, processing latency | Confirms data stays fresh |
| VRP | Total IPv4/IPv6 VRPs, deltas over time, snapshot age | Detects vanished data or abnormal surges |
| Trust chain | TAL, cert, ROA, revocation, expiry errors | Separates data-source faults from bad routes |
| RTR | Active sessions, disconnects, age of router-held data | Confirms routers hold usable VRPs |
| BGP route states | Valid, Invalid, NotFound by peer, prefix, AFI/SAFI | Tracks origin validation outcomes |
| Enforcement | Routes rejected/deprioritized by ROV rules | Verifies policy enforcement |
| Reachability | Path shifts, app errors, critical-prefix impact | Detects operational fallout |
| ROA management | Created/edited/deleted ROAs, new maxLength/ASN, tickets | Catches accidental or unauthorized edits |
| Capacity | Validator/cache and router CPU, RAM, disk, network | Prevents resource-exhaustion failures |

Some products do not expose every metric directly; combine logs, management APIs, BGP telemetry, and monitoring stacks. **Never use rising VRP counts alone** as a quality metric: growth can mean new legitimate ROAs or anomalous shifts needing review.

### 11.2. Sample Log Linking ROV to BGP

~~~text
time=2026-11-28T10:00:00Z
router=edge-lab-01 peer=198.51.100.2
prefix=203.0.113.0/24 origin_asn=AS64497
rpki_state=INVALID
policy_action=REJECT
vrp_snapshot=lab-20261128-a
reason=origin_asn_not_authorized
~~~

This is an **illustrative training log**, not a mandatory router format. Reading it:

1. Router received an update for the example prefix from a peer.
2. Origin AS64497 mismatched the illustrative VRP for AS64496.
3. **This router's** policy rejected the route.
4. The record **does not prove** every router on the Internet rejected it.
5. The record **does not prove** malicious intent; it may reflect an origin typo or faulty ROA.

Pairing router logs with the **exact VRP snapshot at evaluation time** is invaluable: ROAs/VRPs change later, so current state may not explain why an older route scored Invalid.

### 11.3. High-Priority Alerts

- A critical owned prefix **suddenly flips from Valid to Invalid**.
- A ROA is deleted or modified (origin ASN/maxLength) outside change schedules.
- Sharp VRP drops/spikes paired with repo or sync failures.
- Loss of all RTR caches, stale router VRP data, or clock skew.
- Sudden surge in rejected routes following router/validator/policy upgrades.
- Prefix unreachable from independent vantage points right after a ROA edit.
- Peers announcing unexpected origins or out-of-policy subprefixes.

Never declare an incident from a single alert alone. Corroborate **resources, live BGP routes, VRP sets, timestamps, multi-source telemetry, and user impact**.

## 12. Diagnosing RPKI Invalid Routes or Service Outages

When a prefix turns Invalid or vanishes from routing tables, **trace root cause before disabling ROV**, because Invalid can reflect legitimate misconfiguration, route hijacks, or desynchronized data.

~~~mermaid
flowchart TD
    A[Route unexpectedly Invalid / unreachable] --> B{Which prefix and origin ASN does router see?}
    B --> C[Inspect BGP update, AS_PATH, prefix length]
    C --> D{Covering VRP in active cache?}
    D -->|No| E[Check NotFound, TAL, repository, cache freshness]
    D -->|Yes| F{Origin ASN and maxLength match >=1 VRP?}
    F -->|No| G[Check ROA, origin shift, more-specific, resource rights]
    F -->|Yes| H[Check router policy, data, status interpretation]
    G --> I[Remediate with owner, verify data propagation]
    E --> I
    H --> I
    I --> J[Re-verify ROV and multi-vantage reachability]
~~~

### 12.1. Common Error: Right ASN, Prefix Too Long

**Symptom:** ROA is 203.0.113.0/24, AS64496, maxLength 24; BGP announces **203.0.113.0/25** with origin AS64496.

**Outcome:** /25 scores **Invalid** under this VRP because length 25 exceeds maxLength 24.

**Remediation:** investigate why /25 appeared, whether it was approved, and whether Internet filters accept /25. Widen maxLength only if the route is **genuinely needed and authorized**, never blindly raising it just to turn status Valid.

### 12.2. Common Error: Switching Origin ASN Without Updating ROA

**Symptom:** organization moves origin from AS64496 to AS64497 while only the AS64496 ROA exists.

**Outcome:** route with origin AS64497 matching the covering prefix turns **Invalid**. Networks rejecting Invalid can block connectivity for subsets of users.

**Remediation:** verify resource rights and BGP edit, publish the matching ROA via authorized channels, monitor VRP updates and reachability. If rolling back BGP announcements, follow runbooks keeping valid routes intact—never weaken org-wide ROV policy just to bypass one prefix's missing ROA.

### 12.3. Common Error: Validator Sees ROA Yet Router Misses VRP

Possible causes:

- RTR session dropped or blocked by ACL/firewall.
- Validator updated while router holds an older cache/session.
- Wrong AFI/SAFI, cache address, or policy config on router.
- Cache expired or hit sync failure.
- Router evaluates ROV from a different cache instance than the admin inspected.

**Remediation:** inspect both validator and router logs, data timestamps/snapshots, RTR state, and effective policies. Never treat "ROA visible in registry UI" as proof every router received the new VRP.

### 12.4. Common Error: Route Valid Yet Traffic Still Fails

**Valid** covers origin authorization only. Connectivity also relies on:

1. Router selecting and installing the route in the forwarding table.
2. Forward/return paths, peering policies, and propagation.
3. Firewalls/ACLs/VPNs and network-layer enforcement.
4. DNS, endpoints, load balancers, and app health.
5. Congestion, packet loss, or MTU issues along the path.

When a Valid route fails reachability, check all these layers before blaming ROAs.

### 12.5. Common Error: Treating NotFound as Invalid

A prefix lacking a covering ROA/VRP **is not inherently malicious**. Policies dropping all NotFound routes without justification break access to vast portions of the Internet lacking ROAs yet.

**Remediation:** distinguish the three states on routers, verify policy config and exceptions. If stricter rules are desired for your own managed prefixes, target those assets explicitly rather than altering Internet-wide defaults recklessly.

### 12.6. Common Error: Invalid Signature/ROA

Validators reject RPKI objects with broken certificate chains, expiry, revocation, mismatched resource rights, or corrupted repo data. An object **dropped by the validator before emitting VRPs** is not equivalent to a BGP route scoring Invalid.

If no remaining VRP covers a route, it shifts to **NotFound** in the current VRP set even if previously Valid. Separate **RPKI object validation failures** from **VRP-based route evaluation outcomes**.

## 13. Practice: Classifying Routes Offline Without Touching the Internet

This exercise uses documentation prefixes/ASNs. Never build live BGP sessions or edit real ROAs; simply apply exact matching logic.

### 13.1. Fictional Lab VRP Set

~~~json
[
  {
    "prefix": "203.0.113.0/24",
    "maxLength": 24,
    "originASN": "AS64496"
  },
  {
    "prefix": "2001:db8:100::/48",
    "maxLength": 48,
    "originASN": "AS64496"
  }
]
~~~

This JSON is **training data**, not signed ROA objects or a guaranteed output format of any specific validator.

### 13.2. Classifying Announcements

| # | BGP Prefix | Origin | Result |
| --- | --- | --- | --- |
| 1 | 203.0.113.0/24 | AS64496 | **Valid** |
| 2 | 203.0.113.0/24 | AS64497 | **Invalid** |
| 3 | 203.0.113.64/26 | AS64496 | **Invalid** |
| 4 | 198.51.100.0/24 | AS64497 | **NotFound** |
| 5 | 2001:db8:100::/48 | AS64496 | **Valid** |
| 6 | 2001:db8:100::/49 | AS64496 | **Invalid** |
| 7 | 2001:db8:200::/48 | AS64496 | **NotFound** |
| 8 | 203.0.112.0/23 | AS64496 | **NotFound** |

**Explanation:** routes 3 and 6 match ASN yet exceed maxLength. Route 2 matches prefix yet has the wrong origin ASN. Routes 4, 7, and 8 are covered by no VRP in the sample set per validation rules.

### 13.3. Modifying a VRP and Re-Classifying

Suppose we add VRP:

~~~text
203.0.113.0/24, maxLength 26, origin AS64496
~~~

Now **203.0.113.64/26 origin AS64496** turns **Valid**, because a VRP authorizes down to /26. Route **203.0.113.0/24 origin AS64497** stays **Invalid** because its origin matches no VRP in the set.

This illustrates why **maxLength defines authorization scope**, not a knob to make dashboards look "greener."

### 13.4. Checklist When Inspecting a Lab Router

On an authorized router (using exact product/version commands), gather:

1. BGP sessions and peer-received prefixes.
2. Prefix length and **actual origin ASN** parsed by the router.
3. Active VRP/cache set, RTR status, and sync timestamps.
4. RPKI state per route.
5. BGP import rules and actions for Invalid, Valid, and NotFound.
6. Best path/RIB and forwarding table when checking reachability.
7. Logs of rejected routes, state transitions, and cache disconnects.

Favor **read-only commands** and existing data. Never announce bogus routes onto the Internet or alter real ROAs just to test rules. For failover drills, use isolated simulators/labs under authorization.

## 14. Integrated Scenario: Provider Migration Causes RPKI Invalid

**Context:** an organization runs documentation prefix **203.0.113.0/24**, currently originated by **AS64496** with matching ROA:

~~~text
ROA current:
  Prefix: 203.0.113.0/24
  Origin: AS64496
  MaxLength: 24
~~~

Operations plans to migrate to a new provider making **AS64497** the new origin. Without updating ROAs beforehand, ROV-enforcing routers elsewhere start flagging the new announcement **Invalid**. Users across networks report inconsistent connectivity.

### 14.1. Incident Analysis

1. The new route from AS64497 **mismatches** the existing ROA for AS64496.
2. ROV flags it Invalid wherever full validation data exists.
3. Not every network enforces Reject Invalid identically, making impact **uneven**.
4. If the old route still lingers in parts of the network, reachability shifts by vantage point and BGP best path.
5. Raising maxLength from 24 to 32 **never fixes an origin ASN mismatch**; maxLength controls prefix length, not ASN.

### 14.2. Proper Cutover Preparation

When holding resource admin rights:

1. Identify all changing prefixes/ASNs and transitional routes.
2. Publish an additional ROA for AS64497 with **exact needed prefix and maxLength** prior to changing origin.
3. Verify the new VRP passes validator checks and appears on monitoring routers.
4. Align IRR/prefix filters and carrier BGP change windows.
5. Execute the cutover per plan, checking Valid/Invalid states and multi-vantage reachability.
6. Once finished and AS64496 stops originating, revoke the old ROA per approved procedure.

### 14.3. Lesson Learned

Never separate **ROA authorization** from **BGP origination planning**. Maintain one shared checklist spanning IP resource admins, routing engineers, monitoring teams, and carriers.

## 15. Self-Check Questions and Answers

**1. Does RPKI prove the entire AS_PATH is legitimate?**

No. ROA/ROV checks **origin ASN** against prefix and maxLength authorization; earlier path hops require separate policies/mechanisms.

**2. Is a route without a covering ROA Invalid?**

No. Under origin validation rules, if no VRP covers the route, the state is **NotFound**.

**3. Why can maxLength 24 turn a /25 route from the same ASN Invalid?**

Because /25 is more specific than the authorized maximum /24, even though the origin ASN matches.

**4. Two covering VRPs exist: one matches ASN and maxLength, the other does not. Is the route Valid or Invalid?**

**Valid**, because **at least one** covering VRP satisfies all requirements.

**5. If a prefix traverses two carriers, must you publish ROAs for both carriers' ASNs?**

No. Publish ROAs only for **genuinely authorized origin ASNs**, not transit ASNs.

**6. Does RPKI Valid mean the website at that IP is safe?**

No. RPKI does not validate website TLS, DNS records, access control, or OS/app security.

**7. When validators disconnect, should all routes be flipped to Invalid?**

No. Distinguish **unavailable cache data** from **routes violating a covering VRP**; fail-policy must be defined and tested on real routers.

**8. Why can a network still suffer a route leak despite accurate ROAs?**

Because the origin stays valid while **inter-AS propagation** violates relationship policy; ROV does not verify full propagation paths.

**9. Why avoid maxLength /32 on all IPv4 ROAs?**

It needlessly widens subprefix origin authorization, weakening origin control boundaries.

**10. A previously Valid route turns Invalid; what should you check first?**

Prefix, length, BGP origin ASN, current VRPs, ROA change history, validator/cache state, timestamps, and route policies.

**11. Why doesn't an Invalid log prove the announcing carrier is attacking?**

Bad routes can stem from origin migrations missing ROA updates, subprefix typos, unsynced caches, or operational mistakes. Verify evidence and resource rights.

**12. Why re-verify reachability after ROA edits even when portal data looks right?**

Network caches sync at different speeds, BGP applies other policies, and path/app issues can exist independently of RPKI.

## 16. Pitfalls to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "RPKI guarantees no Internet route can be spoofed." | RPKI origin validation protects one specific property with coverage/deployment limits. |
| "Publishing a ROA makes routers automatically drop Invalids." | Routers require VRPs, ROV, and configured/tested import policies. |
| "ROA and VRP are the same thing." | ROAs are signed objects; VRPs are validator-verified payloads. |
| "Invalid definitely means an attack." | Can stem from wrong origin, maxLength, or ROA edit errors. |
| "NotFound definitely means malicious." | May simply lack a covering VRP. |
| "Valid guarantees selection as best path." | BGP still evaluates other attributes and policies. |
| "Valid means AS_PATH isn't forged." | ROA/ROV does not verify the full AS_PATH. |
| "Every upstream ASN belongs in the ROA." | Separate origin ASNs from transit ASNs. |
| "Set widest maxLength to avoid issues." | Expands subprefix authorization beyond real need. |
| "New ROAs take effect everywhere instantly." | Requires repository sync, verification, RTR, and multi-network updates. |
| "RTR session up proves ROV is enforced." | Must inspect route states and policy actions. |
| "If a service breaks, turn off RPKI first." | Inspect prefix/origin/VRP/route policy with controlled rollback. |
| "RPKI replaces firewalls, VPNs, and IDS/IPS." | Defense layers hold distinct objectives and enforcement points. |

## 17. Summary

**RPKI** supplies the certification infrastructure allowing IP resource holders to publish **ROAs** authorizing origin ASNs for BGP prefixes. Validators verify these objects and emit **VRPs**; routers ingest VRPs via **RTR** and run **Route Origin Validation**. The three outcomes—**Valid, Invalid, NotFound**—follow prefix coverage, origin ASN, and maxLength rules.

In operations, having "a ROA" is not enough—it must **match intended routes, validator feeds must stay fresh, routers must enforce sound policies, and change controls must coordinate edits**. RPKI reduces origin hijack risks yet does not validate the whole AS_PATH, stop route leaks, or secure destination applications.

Within **SECURITY_NETWORK_SECURITY**, RPKI acts as an **inter-domain routing integrity layer**, complementing prefix/AS-PATH filtering, firewalls, segmentation, DNS security, VPNs, IDS/IPS, and multi-vantage monitoring. Effectiveness relies on continuous operations, visibility, and coordination among resource holders, BGP operators, and ROV-enforcing networks.

### References

- **RFC 6480 — An Infrastructure to Support Secure Internet Routing:** RPKI architecture and trust chain.
- **RFC 6482 — A Profile for Route Origin Authorizations (ROAs):** structure, origin ASN, prefix, and maxLength in ROAs.
- **RFC 6811 — BGP Prefix Origin Validation:** classification rules for Valid, Invalid, and NotFound.
- **RFC 8210 — The Resource Public Key Infrastructure (RPKI) to Router Protocol, Version 1:** VRP exchange between caches and routers.
- **RFC 8182 — The RPKI Repository Delta Protocol (RRDP):** repository update distribution mechanism.
- **RFC 7730 — Resource Public Key Infrastructure (RPKI) Trust Anchor Locator:** TAL specification.
- **RFC 6487 — A Profile for X.509 PKIX Resource Certificates:** IP/ASN resource certificates.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** illustrative IPv4 blocks.
- **RFC 5398 — Autonomous System (AS) Number Reservation for Documentation Use:** documentation ASNs.
- **RIPE NCC, APNIC, and Regional Internet Registries — RPKI/ROA documentation:** regional resource rights, ROA management, and status checks.
