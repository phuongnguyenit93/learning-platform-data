# Tracking Newly Appearing Devices in DHCP and IP Management

## Learning Objectives

After this lesson, you will be able to:

1. Explain why detecting **newly appearing devices on a network** combines **DHCP, IPAM, asset management, network access control, and Layer-2/Layer-3 telemetry**, rather than merely spotting unseen IP addresses.
2. Accurately interpret **DHCPv4 DORA, DHCP lease/renewal/release, and DHCP relay** events, as well as the differences in **DHCPv6, SLAAC, Router Advertisements (RAs)**, and IPv6 privacy addresses.
3. Correlate **MAC, IP, VLAN/subnet, switch port, SSID/AP, DHCP client identifier, 802.1X/RADIUS identity, and asset ID**, recognizing the limits of each key.
4. Define **`first seen`**, **`last seen`**, **`known asset`**, **`unknown candidate`**, and **`confirmed unauthorized`** accurately, avoiding confusing DHCP IP reuse, roaming, or randomized MACs with new physical hardware.
5. Design a detection, prioritization, and alerting pipeline integrating **DHCP/IPAM, ARP/ND, switches/WLCs, NAC, EDR, SIEM, cloud inventory, and CMDB** with reliability and traceability.
6. Establish a workflow to verify, contain by risk, and respond to **rogue DHCP, unauthorized devices, MAC spoofing, and address conflicts** without disrupting legitimate services.
7. Practice using **offline synthetic data** and an acceptance matrix covering dynamic IPs, static IPs, IPv6, roaming endpoints, and missing or skewed logs.

## 1. Why Track Newly Appearing Devices?

On an enterprise network, a new device might be a newly provisioned employee laptop, a newly mounted IoT camera, an autoscaled VM, a guest smartphone on guest Wi-Fi, a contractor printer, or an **unauthorized** device plugged into the internal LAN.

Tracking new appearances supports:

- **Asset discovery:** knowing what assets just appeared, who owns them, their purpose, and whether they are recorded in CMDB/IPAM.
- **Network Access Control (NAC):** enforcing VLAN/SSID/resource authorization instead of assuming an IP address implies trust.
- **Threat detection:** spotting unfamiliar assets inside the management plane, server networks, or sensitive data segments.
- **Incident response:** tying an IP at incident time to a switch port, DHCP server, network account, and physical hardware.
- **Change management:** reconciling newly observed gear against deployment schedules, hardware swaps, service expansions, and retirements.
- **Address management:** catching duplicate allocations, out-of-scope IPs, DHCP misconfigurations, and unmanaged static IPs.

Within the `SECURITY_NETWORK_SECURITY` module, this capability directly supports **segmentation, firewalls, VPNs, IDS/IPS, DNS protection, wireless security, cloud security, and threat modeling**. Seeing a new endpoint is the trigger for **identity verification and policy enforcement**, not instant proof of compromise.

> **Core principle:** "Newly seen in telemetry" is not the same as "new physical device"; "absent from inventory" is not the same as "malicious"; and "successfully received a DHCP lease" is not the same as "authorized to access sensitive systems."

### 1.1. Easily Confused Concepts

| Concept | Meaning | What Cannot Be Inferred Directly |
|---|---|---|
| **New IP** | An address just allocated/observed | Does not prove a new device exists |
| **New MAC** | A MAC address unseen in the dataset | Does not prove new hardware; MACs can be randomized or spoofed |
| **New DHCP client ID** | A newly seen DHCP identifier | Does not guarantee a 1:1 tie to physical hardware |
| **New lease** | Server just issued a lease or changed binding | Does not prove internal access rights |
| **`First seen`** | Timestamp a telemetry source first observed an entity | Not when the hardware was built or first touched the organization |
| **Unknown asset** | No match in trusted inventory at correlation time | Not automatically an unauthorized device |
| **Unauthorized device** | Device verified as violating zone/access policy | Requires evidence, policy evaluation, and authorized decision |
| **Rogue DHCP server** | Unauthorized server providing DHCP service | A distinct threat; never conflate with an unknown DHCP client |

## 2. What Signals Does DHCPv4 Provide?

**DHCPv4** delivers automatic IPv4 configuration to clients. Initial exchanges typically use four messages—**DORA**:

```mermaid
sequenceDiagram
    participant C as DHCP Client
    participant S as DHCP Server
    C->>S: DHCPDISCOVER (find server)
    S-->>C: DHCPOFFER (propose config)
    C->>S: DHCPREQUEST (request address/config)
    S-->>C: DHCPACK (confirm lease)
    Note over C,S: Via relay across subnets; live flows vary
```

DHCPv4 typically uses **UDP/67 (server)** and **UDP/68 (client)**. Across subnets, a **DHCP relay agent** forwards messages across network boundaries, inserting gateway/relay info into `giaddr` and optionally **Option 82** per hardware and policy.

**Not every client runs full DORA on every connection.** Clients renew or rebind with DHCPREQUEST without sending a new DHCPDISCOVER. Monitoring pipelines that watch only DHCPDISCOVER will miss devices in several scenarios.

### 2.1. DHCPv4 Fields Tied to Identification

| Field / Event | Information Provided | Caveat When Used for Identification |
|---|---|---|
| `chaddr` | Client hardware address inside DHCP message | MAC can be altered, randomized, or spoofed |
| **Option 61 (Client Identifier)** | Client-declared identifier | Can differ from MAC; format/stability varies by client |
| **Option 12 (Host Name)** | Client-proposed hostname | Can be missing, renamed, duplicated, or forged |
| **Option 81 (Client FQDN)** | FQDN metadata for negotiated DNS updates | Proves neither identity nor ownership |
| `yiaddr` / assigned IP | IPv4 offered/assigned by server | Can be recycled or reassigned to another device later |
| **DHCPACK** | Server confirms lease/config | Does not guarantee endpoint stays online afterward |
| **DHCPNAK** | Server denies request in protocol-defined cases | May stem from subnet/config shift, not necessarily attack |
| **DHCPDECLINE** | Client reports offered IP appears in use | Signals IP conflict check; do not jump to spoofing |
| **DHCPRELEASE** | Client signals lease relinquishment | Not every client sends RELEASE on shutdown |
| **Option 82 (Relay Agent Information)** | May supply circuit/remote ID per relay device | Relay source must be trusted; not universally present |
| **Server ID, scope, relay/`giaddr`** | Helps pinpoint issuing server and source network | Must tie logs, VLAN, and server accurately in time |

**Self-reported client fields** such as hostname, client identifier, or vendor-class help categorize hosts, but **are not strong authentication**. Architectures must distinguish infrastructure-recorded fields from endpoint-supplied claims.

### 2.2. A Lease Is Not a User Identity

Example:

```text
10:00 UTC: DHCP server leases 192.0.2.20 to MAC-A
10:30 UTC: MAC-A disconnects or lease expires
11:00 UTC: DHCP server leases 192.0.2.20 to MAC-B
```

A firewall alert at **10:10** and another at **11:10** sharing the same source IP **do not necessarily come from the same device**. Investigations require **accurate timestamps**, lease history, relay/scope, NAT/VPN mappings, and switch/NAC evidence.

Lease records should capture at minimum `lease_start`, `lease_end/expiry`, `observed_at`, server/scope, IP, and client identity **subject to real logging capabilities**. A DHCPACK marks a configuration milestone, **not an endpoint's full online/offline history**.

### 2.3. DHCP Relays and Observation Points

One centralized DHCP server can serve many VLANs/subnets. Without `scope`, `giaddr`, Option 82, or network-device data, lease logs alone rarely reveal **which switch port or SSID** the client used.

```text
Endpoint -- Access switch / AP -- VLAN / DHCP relay -- DHCP server
            |                    |                   |
         Link/port log        Relay info          Lease history
            |                    |                   |
            +--------------- Asset correlation ------+
```

Server logs **may omit the full L2 path**, and MACs inside DHCP payloads cannot safely attribute users on their own. Correlate with **switches/WLCs/NAC** at the same timestamp.

## 3. How Does IPv6 Change Device Identification?

You cannot rely on **DHCPv4 lease logs** to claim complete visibility of devices in a **dual-stack** network.

### 3.1. DHCPv6

DHCPv6 uses **UDP/546 for clients** and **UDP/547 for servers/relays**. A common sequence is `SOLICIT → ADVERTISE → REQUEST → REPLY`, though **Rapid Commit** shortens exchanges when both sides support it.

Key differences from DHCPv4:

- DHCPv6 uses **DUID (DHCP Unique Identifier)** to identify clients/servers and **IAID** to separate identity associations; never map DUID 1:1 to a live MAC by default.
- Relay mechanisms carry link/interface metadata depending on implementation; map them to real zones and ingress paths.
- **`IA_NA`** handles ordinary IPv6 addresses; **`IA_PD`** handles prefix delegation.
- DHCPv6 **is not the universal mechanism delivering default gateways to IPv6 hosts**; router/default-route data normally arrives via **Router Advertisements (RAs)**.
- One device can combine DHCPv6, SLAAC, and static addresses simultaneously.

**A DUID may remain stable across connections on some clients**, yet OS reinstalls, VM cloning, broken images, or privacy settings can alter or duplicate it. Analyze carefully instead of treating "one DUID = one machine" as absolute.

### 3.2. SLAAC, Router Advertisements, and Neighbor Discovery

With **Stateless Address Autoconfiguration (SLAAC)**, hosts generate IPv6 addresses from RA-announced prefixes without requesting an IPv6 address lease from a DHCPv6 server.

Key components:

- **Router Advertisement (RA):** routers announce prefixes and link parameters.
- **Neighbor Discovery (ND):** discovers neighbors/routers and manages link-layer IPv6 bindings; neighbor tables reveal active addresses.
- **Duplicate Address Detection (DAD):** lets hosts verify candidate IPv6 uniqueness on-link per protocol rules.
- **Privacy/temporary IPv6 addresses:** hosts hold multiple addresses and rotate interface identifiers over time to resist tracking.

Thus a single laptop may hold **one Wi-Fi MAC**, **multiple IPv6 addresses**, and **one DHCPv4 lease**—or **zero DHCPv6 leases**. Alerting solely on "unseen IPv6 address" generates massive false positives.

### 3.3. Sources to Combine for IPv6

| Source | Contribution | Limitations |
|---|---|---|
| DHCPv6 logs | DUID, IAID, server-assigned addresses/prefixes, lifetimes | Blind to SLAAC-only addresses |
| Router/host ND caches | Time-bounded IPv6 ↔ link-layer neighbor mappings | Caches can go stale, be spoofed, or be incomplete |
| Switches/WLCs/NAC | Ports/SSIDs and device authentication | Do not inherently observe all host-generated IPv6 addresses |
| IPv6 firewall/flow logs | Actual traffic crossing boundaries | Does not guarantee physical identity linkage |
| EDR/MDM/agents | Full local host addresses, device ID | Limited by agent coverage and collection policy |
| IPAM/CMDB | Prefix ownership, subnets, zones, inventory | Requires timely updates and timestamp correlation |

**IPv4 DHCP snooping does not automatically cover IPv6 threats.** Separately evaluate **rogue RA, rogue DHCPv6, and ND/source-address** protections supported by your switches and WLCs.

## 4. "New Device" Must Be Defined in Context

An effective detector does more than count unseen database keys.

### 4.1. Recommended Lifecycle States

| State | Meaning | Typical Action |
|---|---|---|
| `KNOWN_ACTIVE` | Inventoried/authorized asset with current activity evidence | Routine monitoring |
| `KNOWN_REAPPEARED` | Known asset reappearing after absence | Check port/zone changes if anomalous |
| `NEW_OBSERVED` | First signal of an entity unseen in current source | Gather more telemetry; do not attribute yet |
| `UNKNOWN_CANDIDATE` | No inventory match with sufficient presence evidence for review | Enrich, request owner confirmation |
| `PENDING_REGISTRATION` | New device currently in valid onboarding/enrollment | Restrict to onboarding-zone permissions |
| `AUTHORIZED_NEW` | Verified and approved per policy | Assign owner/asset ID; apply proper NAC profile |
| `UNAUTHORIZED_CONFIRMED` | Confirmed evidence of policy violation in zone | Respond proportional to risk with audit trail |
| `INACTIVE/RETIRED` | Decommissioned or revoked in inventory | Never auto-reauthorize if it reappears |

This is a **lesson state model**, not a fixed product schema. States like `INVESTIGATION_PENDING`, `QUARANTINED`, or `DATA_INSUFFICIENT` can be added as needed.

### 4.2. Three Distinct Meanings of "First Seen"

1. **First seen by source:** the first time **DHCP server A** or **switch B** observed an identifier.
2. **First seen by zone:** the first time an asset appeared in a given VLAN/SSID/management segment, even if already known elsewhere.
3. **First seen enterprise-wide:** the first time the organization recognized a multi-source correlated asset.

Pipelines must attach **source and identification criteria** to every timestamp. A collector newly enabled on DHCP logs today will label hundreds of long-standing devices as "first seen."

### 4.3. New Asset vs. New Attachment vs. New Address

```text
Known asset switches from Wi-Fi to Ethernet
  -> New attachment (interface/port), not necessarily a new asset

Known asset renews onto a different IPv4
  -> New address/lease, not necessarily a new asset

Same phone uses a different private MAC on another SSID
  -> New observed MAC, not necessarily new physical hardware

Unauthorized device plugs into management VLAN
  -> New presence in sensitive zone; higher priority

VM/container created on an autoscaling schedule
  -> New workload instance potentially valid per inventory/IaC
```

Define "new" relative to **what is being protected**: physical machine, network interface, workload, user, session, or network attachment.

## 5. Telemetry Sources: DHCP Is Just One Piece

### 5.1. Evidence Source Matrix

| Source | Useful Evidence | What Must Never Be Claimed from That Source Alone |
|---|---|---|
| **DHCPv4/v6 server** | Leases, client ID/DUID, IP, scope, lease window, server | Client is still online or authorized to access applications |
| **DHCP relay / Option 82** | Circuit/relay ID, source subnet depending on setup | Authenticated user identity |
| **Switch MAC/FDB table** | MAC recently learned on port/VLAN | MAC is genuine or host stayed attached after aging |
| **Switch port link events** | Link up/down, port, PoE state | Exactly one endpoint exists; unmanaged switches hide multiple devices |
| **ARP table / ARP inspection** | Point-in-time IPv4 ↔ MAC/neighbor | ARP is strong authentication or never stale |
| **IPv6 ND table** | IPv6 ↔ neighbor/link-layer binding | One IPv6 equals one physical machine |
| **802.1X/RADIUS accounting** | Authenticated principal/device, NAS, port/SSID, session | One principal equals one physical host in all setups |
| **Wireless controller/AP** | Association/disassociation, SSID, AP, client MAC | Private MAC is durable across SSIDs |
| **NAC/MDM/EDR** | Device ID, posture, certificates, managed status | Agents exist on all BYOD/IoT devices |
| **IPAM/CMDB** | IP/subnet/owner, asset lifecycle, expected role | Inventory is never stale or wrong |
| **Firewall/NetFlow/IPFIX** | Live source–destination–port flows over time | Who the user is when seeing only IP/NAT |
| **DNS/DHCP dynamic DNS** | Hostname/FQDN tied to address | Hostname is trustworthy identity |
| **Cloud/IaC/Kubernetes** | VM instance ID, NIC ID, workload identity, deployment | Ephemeral workload IP/MAC stays stable |

Sources report **different truths**: DHCPACK says the server leased an IP; AP association says a station joined wireless; RADIUS Access-Accept says credentials passed; firewall logs say a flow traversed; CMDB says **intended owner**. Keep these distinct rather than collapsing them into "device authorized."

### 5.2. Coverage and Blind Spots

- **Static IPv4:** statically configured devices never request DHCP leases.
- **IPv6 SLAAC:** devices communicate over IPv6 with zero DHCPv6 records.
- **Guest Wi-Fi / captive portal:** one device appears with SSID-specific randomized MACs.
- **VPN/cloud overlays:** firewall-observed IPs may be tunnel, NAT, or proxy IPs rather than endpoint Wi-Fi addresses.
- **Containers/VMs:** workloads spin up and tear down quickly with recycled IPs.
- **SPAN/collector outages:** missing telemetry from a sensor drop never means zero devices.
- **Unmanaged switches:** multiple MACs appear behind one access port, breaking 1:1 port-to-device mapping.
- **Dual-stack:** IPv4 and IPv6 may surface in different logs; merge to one asset only with corroboration.

Inventories must explicitly record **covered networks, observed protocols, and missing data sources**.

## 6. Identity Linkage: Never Depend on One Key Alone

### 6.1. Identification Signal Hierarchy

Illustrative table of **confidence under verified conditions**:

| Signal | Suitability for Asset Linkage | What to Verify |
|---|---|---|
| **Managed device ID / device certificate** | High when provisioned and authenticated properly | Cloning/compromise, cert lifecycle, mapping to asset |
| **802.1X EAP-TLS identity + RADIUS session** | Strong for wired/Wi-Fi sessions when configured cleanly | Who uses machine/cert, NAS/port/SSID, session window |
| **Cloud instance/network-interface ID** | Strong within respective account/provider | Instance lifecycle, account/project/region, recreation |
| **MAC + switch port + VLAN + timestamp** | Useful attachment evidence | MAC spoofing, private MACs, downstream hubs/switches |
| **DHCPv4 client ID / DHCPv6 DUID** | Useful to chain leases per client | Changes, reuse, cloning, implementation differences |
| **IPv4/IPv6 address** | Suitable for transient lookup within exact window | Lease reuse, NAT, multiple addresses, SLAAC |
| **Hostname / vendor class / OUI** | Helpful classification hints | Easily spoofed, duplicated, randomized, inaccurate OUI |

This is not a standardized numerical scoring scheme. A poorly issued certificate or compromised endpoint still carries risk. Conversely, an IoT device lacking EDR or 802.1X may be legitimate and require compensating detection controls.

### 6.2. MAC Randomization and Address Spoofing

Many operating systems use **private/randomized MACs** on Wi-Fi for privacy. A MAC may stay fixed on one network yet differ on another, or rotate periodically/upon config changes per OS rules.

Implications:

- One phone can generate **multiple observed MACs** across SSIDs.
- Vendor/OUI lookups fail on locally administered addresses.
- A "new" MAC after roaming or config reset **is not necessarily a new device**.
- **MAC spoofing** can mimic randomized MACs; a single address bit cannot distinguish them.

To curb false positives, tie records to **Wi-Fi/802.1X identity, device certificates, WLC sessions, and asset registries** per policy and privacy limits. Never treat MAC randomization as inherently malicious.

### 6.3. One IP Over Time Can Belong to Multiple Devices

If IPAM shows `192.0.2.30` belonged to `asset-A` and later `asset-B`, a flow log containing only IP and timestamp must be joined with:

1. DHCP lease history or static IP ownership at that timestamp.
2. VLAN/VRF/network segment to avoid cross-domain IP collisions.
3. NAT/CGNAT/VPN mappings if applicable.
4. Switch FDB/ARP/ND/WLC associations or NAC sessions.
5. Asset owners, certificates, or device identities where logged.

Never spin up a new asset for every new IP, and never merge two distinct assets just because they reused the same IP.

## 7. Event Processing and IPAM Reconciliation Pipeline

A pipeline can be structured as:

```mermaid
flowchart TD
    D["DHCPv4/v6 + relay"] --> I["Ingest + normalize"]
    S["Switch/WLC + ARP/ND"] --> I
    N["NAC/RADIUS + EDR"] --> I
    I --> V["Validate source / UTC / dedup / data quality"]
    V --> C["Correlate by asset, VLAN, IP/MAC, and time"]
    C --> A["Reconcile CMDB/IPAM + expected zone + change tickets"]
    A --> P{"Known and policy-compliant?"}
    P -- "Yes" --> K["Update last_seen / attachment"]
    P -- "Unclear" --> U["Unknown candidate + evidence + confidence"]
    P -- "Clear violation" --> H["Risk review / NAC policy / incident"]
    U --> T["Triage + owner verification"]
    T --> A
    H --> L["Audit + revoke/quarantine if approved"]
    K --> O["Telemetry + coverage metrics"]
    L --> O
```

### 7.1. Event Normalization

Example **synthetic** record:

```json
{
  "event_id": "evt-dhcp-20261128-012",
  "event_type": "dhcpv4.lease_ack",
  "occurred_at": "2026-11-28T08:10:00Z",
  "ingested_at": "2026-11-28T08:10:03Z",
  "source_system": "dhcp-server-lab-01",
  "site_id": "site-lab-01",
  "network_context": {
    "vlan_id": 30,
    "vrf": "guest",
    "subnet": "192.0.2.0/25",
    "relay_id": "relay-lab-01"
  },
  "observed_identity": {
    "mac": "7a:a1:a2:a3:a4:a5",
    "dhcp_client_id": "client-lab-024",
    "hostname_claimed": "phone-guest"
  },
  "assigned_ipv4": "192.0.2.42",
  "lease_expires_at": "2026-11-28T10:10:00Z",
  "correlation": {
    "asset_id": null,
    "identity_confidence": "unverified",
    "inventory_match": "none"
  }
}
```

`occurred_at` and `ingested_at` differ because logs arrive delayed. The MAC/hostname/client ID here **are not verified identities**. `asset_id: null` simply states no inventory linkage was found at processing time.

### 7.2. Fields Worth Storing

- **Event ID, type, and source** for deduplication and traceability.
- **UTC event time + ingestion time**, precision, and clock skew if known.
- **Site / VRF / VLAN / subnet / SSID / AP / switch & port** where collectable.
- **DHCP server / scope / relay / Option 82 / message type**, lease start/expiry times.
- **MAC/client identifier/DUID/IAID/IPv4/IPv6** with per-field confidence metadata.
- **Authenticated device/principal/session ID** from NAC/RADIUS when present and authorized.
- **Asset ID, owner, expected zone, approval/change ticket**, inventory revision.
- **Detection rule, confidence, reason, action, action outcome**.
- **Source health/sampling/coverage**, as detectors cannot outperform input telemetry.

**Never collect sensitive user-device data arbitrarily.** MACs, IPs, hostnames, users, and attachment locations can constitute personal or linkable data; enforce access controls, purpose limitation, and retention policies.

### 7.3. Time- and Context-Aware Correlation

Logical correlation model:

```text
Candidate identity =
  strong_device_identity (if authenticated)
  OR
  evidence bundle (site + VLAN/SSID + MAC/client ID + time window)
  + network attachment (port/AP/relay)
  + inventory/owner/change context

IP is treated as a time-bounded attribute:
  (VRF/site, IP, valid_from, valid_to, source)
```

Use **half-open intervals** `[start, end)` so an IP at a lease transition boundary isn't assigned simultaneously to two owners, while treating missing or late logs as **unknown** rather than guessing a single host.

Well-engineered pipelines retain **multiple identity hypotheses** with confidence scores instead of forcing premature merges on weak evidence.

## 8. Risk-Based Detection Rules for New Devices

### 8.1. Example Rules

| Condition | Initial Interpretation | Suggested Priority |
|---|---|---|
| First-time MAC/client ID in **guest VLAN**, with DHCPACK and AP association | New guest device; likely legitimate visitor | Low; ensure guest policy holds |
| First-time MAC in **management VLAN**, switch port link-up, no NAC match | Unfamiliar device in sensitive segment | High; verify immediately |
| Known asset changes IPv4 under same cert/RADIUS identity | Likely legitimate address churn | Informational |
| New MAC yet known authenticated device ID | Possible private MAC or new adapter | Review if zone/port is unusual |
| Static IP missing from IPAM, active in ARP + switch FDB | Unknown static endpoint candidate | Medium/high depending on zone |
| Unauthorized DHCP server sends OFFER/ACK on access port | Rogue DHCP risk; handle separately | High; possible infrastructure fault |
| Same IP in same VRF/VLAN contested by two MACs | IP conflict/spoofing/misconfiguration | Medium/high by impact |
| Same DHCP client ID active across multiple hosts concurrently | Clone/bug or ID collision | Investigate; do not jump to botnet |
| New cloud VM with valid instance ID and deployment ticket | Approved new workload | Informational; update inventory |

**Thresholds and priorities are illustrative**, depending on environment, zone sensitivity, visibility, and enterprise policy. A host lacking DHCP logs **must never be presumed safe**.

### 8.2. Minimum Corroboration Before Alerting

For **unidentified new devices**, require one or more corroborating signals:

- New DHCP lease **plus** WLC association or switch FDB at the same site/zone.
- Switch port link-up **plus** MAC generating traffic/ARP/ND within the same window.
- Static IP lacking DHCP yet confirmed present by **ARP/ND + switch port**.
- NAC authenticates a device identity lacking an inventory match—often higher priority than a bare MAC event.
- DHCPOFFER from an unauthorized server on an untrusted port—classified as **rogue server detection** under its own runbook.

If only **one new IP appears in flow logs**, emit `unattributed_new_address` or `insufficient_identity_data` rather than claiming "an unknown computer entered the LAN."

### 8.3. Priority Is Not Attack Probability

A triage scoring model weighs:

1. **Zone sensitivity:** guest, user LAN, server, production, management/OOB.
2. **Identity assurance:** verified certificate, RADIUS session, MAC/port, IP-only.
3. **Inventory mismatch:** missing owner, outside allowed ranges, wrong expected VLAN.
4. **Traffic behavior:** denied connection attempts, IDS/IPS hits, DNS, admin access.
5. **Blast radius:** critical infrastructure vs. restricted IoT.
6. **Temporal novelty:** first appearance after long absence and alignment with change schedules.

An unknown candidate on a management VLAN warrants **high** severity even with medium **identity confidence**. Conversely, a guest VLAN lease may have high certainty that "a client exists" yet carry low security risk when segmentation holds.

**Severity**, **confidence**, and **identity assurance** are distinct concepts; store them in separate fields.

## 9. Controlling Rogue DHCP, Spoofing, and Unauthorized Access

### 9.1. Rogue DHCP Server

An unauthorized device returning DHCP OFFER/ACK can push **bogus gateways, DNS, or IP configs** to clients, causing outages, traffic diversion, or weakened controls.

Common defenses:

- **DHCP snooping** on supporting switches: permit server-side messages only on trusted ports (e.g., uplinks to authorized DHCP servers/relays); drop on untrusted access ports.
- Segment VLANs, govern servers/relays, and maintain an **authorized DHCP servers** list.
- Alert on **DHCPOFFER/DHCPACK from unapproved sources** at unexpected locations.
- Apply rate limiting and DHCP service protection per hardware capability; monitor outages and relay errors.
- Periodically audit Wi-Fi, access switches, hypervisor vSwitches, and labs/VMs running local DHCP servers.

**Never enable DHCP snooping network-wide without verifying topology.** Wrong trusted ports block legitimate DHCP and lock clients out of addresses.

### 9.2. Dynamic ARP Inspection (DAI) and IP Source Guard

On supporting switches:

- **Dynamic ARP Inspection (DAI)** validates ARP messages against trusted bindings, often sourced from the DHCP snooping database.
- **IP Source Guard** restricts source IP/MACs on ports against bindings/ACLs on supporting platforms.
- DHCP snooping bindings supply IP–MAC–VLAN–port data for these controls.

However, **static-IP devices** lack dynamic DHCP snooping bindings and need **static bindings/ACLs or carefully designed trust exceptions**; omitting them breaks servers, IoT, or infrastructure.

DAI protects IPv4 ARP only; for IPv6, evaluate **RA Guard, DHCPv6-Shield, ND inspection, and IPv6 source guard** within vendor capabilities and limits. RA Guard requires safe extension-header/fragmentation handling; never assume every switch offers identical enforcement.

### 9.3. NAC/802.1X and Onboarding Zones

**802.1X/EAP** authenticates access on switches/Wi-Fi where endpoints and infrastructure support it. NAC uses **RADIUS, dynamic VLANs, dACLs, roles/SGTs, or CoA/reauthentication** depending on platform to place devices into right zones.

A sound control flow:

1. Device attaches; switch/AP emits **port/link or association** event.
2. NAC evaluates user/device identity, certificates, and posture if applicable.
3. Unknown/unmanaged endpoints land in a tightly restricted **guest/onboarding/remediation zone**.
4. DHCP/IPAM assigns an IP matching that zone; inventory updates upon approval.
5. Only after passing policy does NAC/PEP permit internal networks/resources.
6. Upon revocation or non-compliance, reauthorize/disconnect/quarantine per runbook.

**MAC Authentication Bypass (MAB)** accommodates devices lacking 802.1X, yet is weaker than certificates because MACs can be spoofed. Compensate with dedicated segments, port location limits, owners, and close monitoring.

### 9.4. IPAM Does Not Replace Firewalls

Recording an IP/host in IPAM merely **organizes metadata**; blocking unauthorized access requires **NAC, switch port policies, firewalls, microsegmentation, VPN/ZTNA, and application authorization**.

An unknown device receiving a DHCP IP inside a guest VLAN isolated from production is a **much safer architecture** than letting any IP-bearing client reach internal networks.

## 10. Designing by Zone and Environment

### 10.1. Control Depth by Zone

| Zone | Typical "New Device" | Monitoring Policy |
|---|---|---|
| **Guest Wi-Fi** | Visitor/phone with private MAC | Log sessions and sponsors if needed; client isolation, Internet egress, time limits |
| **Employee LAN/Wi-Fi** | New laptop, SSID switch, NIC swap | Correlate 802.1X/MDM, owner, expected role; alert on unregistered gear |
| **IoT/OT** | Cameras, printers, sensors, PLCs per policy | Strict inventory, service allowlists, port/segment locks, change windows |
| **Server/data center** | Bare-metal, VMs, appliances | Correlate deployments/IaC, hypervisor inventory, IPAM, and firewalls |
| **Management/OOB** | Admin appliances, console servers/BMCs | Highest priority on unknown devices/ports; dedicated management network |
| **Cloud VPC/VNet** | VMs/NICs, autoscaled workloads | Instance IDs, security groups/NSGs, cloud inventory, activity logs |
| **Kubernetes** | Short-lived pod IPs, new nodes | Separate pod/workload vs. node; correlate cluster/namespace/deployment/owner |
| **VPN/remote access** | New client tunnels, virtual adapters | IdP/session/device IDs, VPN IP mappings, remote posture |

In autoscaling environments, "new IPs" occur continuously and validly. Track by **workload identity, deployment, namespace, and cloud resource ID** instead of treating every IP as new hardware.

### 10.2. Wi-Fi and Roaming

In Wi-Fi, one station roams across APs, renews IPs, or switches BSSIDs while remaining one device. WLCs log **association, reassociation, authentication, disassociation**, SSID, and client MAC.

To avoid double counting:

- Group roaming events under a single **wireless session** when the WLC supplies reliable session IDs.
- Correlate session start/end timestamps with 802.1X/MDM identities when present.
- Never mint a "new device" every time a client switches APs.
- With private MACs, separate **per-SSID identity** from **managed device identity**; never track individuals beyond authorized purpose and scope.

## 11. Response Lifecycle and Investigation Runbook

### Phase A — Confirm the Event

1. Verify **event type**: new lease, renewal, switch MAC learned, AP association, ND neighbor, rogue offer, or inventory mismatch.
2. Check **source health**, duplicate ingestion, lag, and UTC timestamps.
3. Match asset/identifier across **site, VRF, VLAN, port/AP, and time window**.
4. Check for legitimate IP change, MAC rotation, roaming, or workload autoscaling.
5. Tag **`new observed`** or **`unknown candidate`** with confidence—never jump straight to unauthorized.

### Phase B — Enrich and Determine Authorization

6. Query CMDB/IPAM, owners, onboarding requests, change tickets, and approved hardware lists.
7. Check RADIUS/NAC, MDM/EDR, device certificates, and Wi-Fi/VPN sessions.
8. Verify expected zone; is the device improperly sitting in management/production?
9. Check firewall/NetFlow/DNS/IDS logs for post-arrival activity.
10. If unclear, escalate to **network owner, asset owner, or SOC** for confirmation.

### Phase C — Controlled Risk Mitigation

11. For unapproved devices, enforce **least privilege / onboarding / quarantine** via NAC as authorized rather than shutting down entire subnets.
12. If rogue DHCP/RA is detected, isolate the **unauthorized emitter** at its port/SSID/VM segment and audit relay/trusted uplinks.
13. If compromise is suspected, engage incident response to preserve logs and examine hosts/credentials.
14. Disable ports, shift VLANs, or block networks strictly via **approved runbooks** with rollback and backup management access.
15. Document **action, owner, timestamp, PEP outcome, user impact, justification, and ticket**.

### Phase D — Close the Loop

16. If legitimate, register asset ID, owner, expected zone, policy, and lifecycle.
17. If confirmed unauthorized, update the incident with evidence, remediation steps, and resolution time.
18. If a false positive from MAC randomization, IP reuse, or missing logs, refine correlation rules.
19. Audit stale IPAM records, lease bindings, exceptions, and telemetry coverage.

**Never close an action as "device blocked" merely because a NAC/API accepted the call.** Verify the enforcement point actually applied the profile/ACL or port state and test traffic behavior.

## 12. Monitoring: What to Report and Measure?

### 12.1. Actionable Alert Example

```json
{
  "alert_id": "new-asset-20261128-018",
  "alert_type": "asset.unknown_network_presence",
  "first_seen_at": "2026-11-28T08:10:00Z",
  "last_seen_at": "2026-11-28T08:11:00Z",
  "site": "site-lab-01",
  "vlan": 30,
  "zone": "guest",
  "mac_observed": "7a:a1:a2:a3:a4:a5",
  "ip_observed": "192.0.2.42",
  "evidence_sources": [
    "dhcp-server-lab-01",
    "wlc-lab-01"
  ],
  "asset_id": null,
  "classification": "unknown_candidate",
  "identity_confidence": "low",
  "risk_priority": "low",
  "policy_action": "guest_only",
  "investigation": "Check sponsor and guest session before inventory merge"
}
```

This record is completely **synthetic**. Priority is `low` because the **guest zone is already constrained**, not because the MAC identity is proven benign. The exact same observation on a management VLAN would carry much higher priority.

### 12.2. Operational Metrics

| Metric | Meaning |
|---|---|
| **Unknown candidates/site/day** | Rate of inventory-unmatched devices grouped by zone |
| **New observations by source** | Counts of leases, port links, WLC joins, ND; reveals coverage shifts |
| **Unknown resolved within SLA** | Speed of verifying and assigning owners after alerts |
| **Unmanaged devices in sensitive zones** | High-priority exposure metric |
| **Rogue DHCP/RA events** | Unauthorized server/router events requiring source verification |
| **Identity match rate** | Share of events linked to high-confidence asset IDs |
| **False positive reasons** | MAC randomization, IP reuse, roaming, new log source, autoscale |
| **Lease conflict / DECLINE count** | Indicators of addressing faults or duplicate allocation |
| **Policy enforcement success** | Confirmed PEP enforcement rather than API calls sent |
| **Telemetry health** | DHCP log coverage, switch/WLC exports, event lag, NTP drift |

**Falling candidate counts are not automatically good news:** sensors may have stopped, DHCP servers may lack logging, or hosts shifted to static IPs or IPv6 SLAAC. Monitor health and coverage **independently of detection alerts**.

## 13. Data Protection, Privacy, and Log Integrity

Asset-discovery datasets link **IP/MAC addresses, office locations, SSIDs, users, timestamps, and access activity**. Therefore:

- Collect strictly for defined security/operational purposes under current policies and regulations.
- Enforce role-based access; do not expose personal movement/connection histories to all staff.
- Protect log transport and storage with authentication, encryption, and tamper controls.
- Set retention periods matched to investigation and legal needs rather than storing all logs forever.
- Pseudonymize/hash identifiers in aggregate analytics where appropriate, accounting for time-correlation impacts.
- Log policy/rule versions and data sources to spot tampered logs or untrusted feeds.
- Sync clocks via NTP, record UTC alongside timestamp sources, and monitor clock skew and ingestion lag.
- Keep **client-claimed hostnames** separate from system-authenticated identities.

Sound data governance improves **evidentiary quality** in incidents while preventing unfair attribution to individuals.

## 14. Offline Lab: Multi-Source Device Correlation

This lab uses **synthetic data**: no scanning, no rogue DHCP/RA injection, and no production changes.

### 14.1. Topology and Expectations

Suppose the lab contains:

```text
Site: site-lab-01
VLAN 10 (employee): 192.0.2.0/26
VLAN 30 (guest):    192.0.2.64/26
VLAN 40 (lab IoT):  192.0.2.128/26
Management VLAN:    198.51.100.0/25

Observation sources:
- DHCP server and relay (IPv4)
- Switch MAC/FDB/ARP
- WLC wireless association
- NAC/802.1X device identity
- Asset inventory/IPAM
```

These blocks are **documentation addresses**, not live Internet configs. Define every VLAN/VRF clearly to avoid conflating IPs across namespaces.

### 14.2. Synthetic Observation Data

| Event | Observed MAC | IP | VLAN | Source | Identity / Match |
|---|---|---|---:|---|---|
| E1 | `02:00:00:00:10:01` | `192.0.2.20` | 10 | DHCPACK | MAC in inventory |
| E2 | `02:00:00:00:10:01` | `192.0.2.20` | 10 | Switch FDB | Same MAC and zone |
| E3 | `7a:a1:a2:a3:a4:a5` | `192.0.2.80` | 30 | DHCPACK | No asset ID yet |
| E4 | `7a:a1:a2:a3:a4:a5` | `192.0.2.80` | 30 | WLC association | No asset ID yet |
| E5 | `02:00:00:00:40:09` | `192.0.2.150` | 40 | Switch FDB | Static IP, missing from inventory |
| E6 | `02:00:00:00:40:09` | `192.0.2.150` | 40 | ARP | No DHCP lease |
| E7 | `7e:b1:b2:b3:b4:b5` | `192.0.2.21` | 10 | RADIUS session | `device-cert-001` in inventory |
| E8 | `7e:b1:b2:b3:b4:b5` | `192.0.2.21` | 10 | DHCPACK | Private MAC differs from registered machine |

**Expected answers:** E1/E2 is a known asset; E3/E4 is an unknown guest candidate; E5/E6 is an unknown **static-IP** candidate in lab IoT; E7/E8 carries an authenticated device identity linking it to a known asset despite the new MAC. Never declare E3–E6 rogue or malicious without further evidence.

### 14.3. Illustrative Offline Python Correlation

This snippet uses in-memory lists only—**opening no sockets and touching no network**:

```python
from collections import defaultdict

events = [
    ("02:00:00:00:10:01", 10, "dhcp_ack", None),
    ("02:00:00:00:10:01", 10, "switch_fdb", None),
    ("7a:a1:a2:a3:a4:a5", 30, "dhcp_ack", None),
    ("7a:a1:a2:a3:a4:a5", 30, "wlc_association", None),
    ("02:00:00:00:40:09", 40, "switch_fdb", None),
    ("02:00:00:00:40:09", 40, "arp_neighbor", None),
    ("7e:b1:b2:b3:b4:b5", 10, "radius_session", "device-cert-001"),
    ("7e:b1:b2:b3:b4:b5", 10, "dhcp_ack", None),
]

# Assume asset inventory holds trusted data from management systems.
known_macs = {"02:00:00:00:10:01"}
known_device_ids = {"device-cert-001"}

by_attachment = defaultdict(lambda: {"sources": set(), "device_ids": set()})
for mac, vlan, source, device_id in events:
    entry = by_attachment[(vlan, mac)]
    entry["sources"].add(source)
    if device_id:
        entry["device_ids"].add(device_id)

for (vlan, mac), entry in sorted(by_attachment.items()):
    known = (
        mac in known_macs
        or bool(entry["device_ids"] & known_device_ids)
    )

    # Lab assumption: >=2 telemetry types suffice to form a candidate.
    has_corroboration = len(entry["sources"]) >= 2

    if known:
        status = "KNOWN_ASSET"
    elif has_corroboration:
        status = "UNKNOWN_CANDIDATE"
    else:
        status = "NEEDS_MORE_EVIDENCE"

    print(
        f"vlan={vlan} mac={mac} status={status} "
        f"sources={','.join(sorted(entry['sources']))}"
    )
```

Expected classification output:

```text
VLAN 10, MAC 02:00:00:00:10:01 -> KNOWN_ASSET
VLAN 10, MAC 7e:b1:b2:b3:b4:b5 -> KNOWN_ASSET (via device ID)
VLAN 30, MAC 7a:a1:a2:a3:a4:a5 -> UNKNOWN_CANDIDATE
VLAN 40, MAC 02:00:00:00:40:09 -> UNKNOWN_CANDIDATE
```

**Limitations of the snippet:** ignores event timestamps, IP reuse, MAC cloning, source trust, multiple sites/VRFs, session lifetimes, delayed logs, and certificate trust. Production systems require **site/VRF/VLAN/time window** context, source verification, and investigation state rather than treating "two sources" as a security absolute.

### 14.4. Why Not Detect New Devices Solely from DHCPACK?

In the examples above:

- The static-IP device on VLAN 40 produces **FDB + ARP** without any DHCPACK.
- The authorized device using a **new private MAC** is recognized via certificate/RADIUS.
- Known hosts receive new leases when moving zones or renewing after outages.
- New VMs receive dynamic IPs that should map to **instance/deployment** rather than IP numbers.

A detector checking only `DHCPACK && MAC not in inventory` both **misses static IPs** and **creates false positives** on legitimate changes.

## 15. Production System Acceptance Matrix

| Test Case | Simulated Signal | Expected Outcome |
|---|---|---|
| New host joins guest VLAN | DHCPACK + AP association, absent from inventory | Candidate under guest policy; not flagged as attack |
| Known laptop changes IP | New lease, same device identity | Updates IP/`last_seen`; no duplicate asset created |
| Wi-Fi roaming | Changes AP, same authenticated session/device | Updates attachment; no "new device" created |
| Randomized MAC on another SSID | New MAC yet managed certificate | Links to asset if evidence suffices; preserves MAC trail |
| Static IPv4 | No DHCP; FDB + ARP present | Candidate discovered from non-DHCP sources |
| IPv6 SLAAC | New IPv6 ND/flow, no DHCPv6 record | Not ignored as nonexistent; triggers IPv6 identity correlation |
| IPv6 privacy rotation | Multiple IPv6 addresses for same endpoint | Does not spawn an asset per address |
| Approved autoscaled VM | New VM/NIC ID with deployment/owner | New authorized workload; inventory updated |
| Rogue DHCP Offer | Unlisted server on access port | Dedicated rogue-DHCP alert; checks trusted ports |
| Duplicate IPv4 | Two MACs claim same IP in same VRF/window | Conflict investigation; does not auto-declare spoofing |
| Identical IP in two VRFs | Matching IPs across distinct VRFs | Entities never merged |
| Delayed DHCP logs | Lease event arrives after WLC event | Correlated by event time; no duplicate alert |
| Collector stops logging | DHCP logs drop while switches learn MACs | Telemetry-health alert; state kept unknown |
| RADIUS/NAC outage | Auth data missing while guest DHCP issues IPs | Never treated as authorized for internal network |
| NAC quarantine | Policy pushed to PEP | Enforcement confirmed and paths to sensitive assets blocked |
| Rollback after false positive | Legitimate host mistakenly blocked in lab | Profile restored, root cause audited, rule refined |

**Never plug unauthorized gear into production to test detection.** Use event replay, isolated labs, synthetic data, and policy checks with authorized test assets.

## 16. Investigating Tricky Cases

### 16.1. DHCP Lease Exists Yet No Switch MAC Appears

Hypotheses:

- Switch events are delayed or MAC/FDB entry aged out.
- Endpoint disconnected right after DHCPACK.
- Lease arrived via relay from another network lacking switch telemetry.
- Port sits on Wi-Fi/WLC, vSwitch, or overlay rather than expected access switch.
- Client-reported MAC differs from MAC learned by switch (config, intermediary, or spoofing).

Action: inspect **relay/scope, NAS/port/AP, event timestamps, and source health**; never declare "MAC spoofing" solely from two mismatched logs.

### 16.2. Switch Shows Unfamiliar MAC Yet DHCP Server Has No Lease

Possibilities:

- Host uses **static IPv4**.
- Host uses **IPv6/SLAAC only**.
- Another DHCP server served it or relay logging failed.
- Host has not requested an IP yet, emitting only Layer-2 frames.
- An intermediate switch/hypervisor bridges multiple MACs.

Action: inspect **FDB port/VLAN, ARP/ND, RADIUS/WLC, IPAM, traffic logs**, and topology. Distinguish intermediate networking gear MACs from end hosts.

### 16.3. One MAC Appears on Two Different Ports

Possible causes:

- Roaming, moving ports, swapping docking stations.
- Redundancy/virtualization, L2 topology, or normal MAC movement in certain designs.
- MAC spoofing/duplication, L2 loop, or switch misconfiguration.

Action: check timestamps, switch MAC-move events, topology, and 802.1X authentication. **Appearing on two ports at different times** does not mean two hosts spoofed concurrently.

### 16.4. Unknown Device in the Management VLAN

This is a sensitive zone requiring **immediate yet controlled verification**:

1. Identify port/interface, IP/MAC, device type, and telemetry sources.
2. Compare against change windows, asset inventory, and network/BMC tickets.
3. Check AAA/NAC/EDR and access attempts toward management services.
4. If policy violation is confirmed and runbooks authorize, restrict flows/port or quarantine to protect management planes.
5. Preserve logs, confirm firewall/NAC enforcement, and avoid locking yourself out of infrastructure.

Never run "subnet-wide scans to hunt rogue gear" without authorized scope; prioritize **passive telemetry and existing infrastructure controls**.

## 17. Anti-Patterns and Fixes

| Anti-Pattern | Why It Fails | Fix |
|---|---|---|
| `Every new IP = new device` | DHCP renew/reuse, IPv6 privacy, and NAT inflate counts | Entity correlation + time-bounded IP bindings |
| `Every new MAC = rogue` | Private MACs, NIC swaps, and VMs are normal | Device identity/NAC + zone/owner/change checks |
| Using DHCPv4 logs alone | Misses static IPv4, IPv6 SLAAC, DHCPv6 | Add switches, ARP/ND, IPv6, and cloud inventory |
| Identifying solely by hostname/OUI | Client-claimed; private MACs defeat OUI | Prioritize verified identity; treat hostname/OUI as hints |
| Omitting VLAN/VRF/site | Overlapping private IPs merge erroneously | Enforce namespace and topology in correlation |
| Using ingestion time as event time | Delayed logs distort "first seen" | Normalize UTC, handle watermarks/late events |
| Treating DHCPACK as authorization | IP issuance never replaces NAC/AAA/segmentation | Enforce authorization at PEPs and apps |
| Enabling DHCP snooping blindly | Breaks legitimate relays/uplinks | Map trusted/untrusted ports and stage rollout |
| Enabling DAI without static-IP prep | Breaks static servers and IoT | Configure static bindings/ACLs and test |
| Auto-disabling ports on unknown MAC | Drops APs, hypervisors, valid users | Risk-tier, require approval, reversible quarantine |
| Ignoring IPv6 | Blind spot for IPv6-capable hosts | Cover RA/ND/DHCPv6/NAC and dual-stack policy |
| Ignoring telemetry health | Zero alerts caused by silent collector failure | Monitor exporters/collectors and missing feeds |
| Broad user tracking retention | Privacy and abuse exposure | Purpose limitation, RBAC, retention, and audits |
| Adding IPAM entries without owners | Inventory fills with unactionable records | Enforce onboarding and lifecycle reviews |
| Forgetting revocation at retirement | Old devices retain access | Revoke credentials/NAC policies on retirement |

## 18. Review Questions and Answers

**Q1 — New IP or new device?** Laptop `asset-101` previously used `192.0.2.20` and received `192.0.2.21` after switching Wi-Fi. NAC confirms the same certificate. Is this a new device?

**Answer:** No basis to call it a new device. It is likely a **new address/attachment** for a known asset. Update IP history and location.

**Q2 — DHCP and static devices.** A switch sees a new MAC on an access port, ARP shows a static IP, and the DHCP server has no lease. Should it be ignored because DHCP is empty?

**Answer:** No. **Absence of a DHCP lease does not prove absence of a host**. Check switches, ARP, NAC, IPAM, and owners to verify.

**Q3 — DHCPv6 and SLAAC.** A device holds multiple IPv6 addresses and zero DHCPv6 records. Is monitoring broken?

**Answer:** Not necessarily. The host may use **SLAAC and temporary IPv6 addresses**. Check RA, ND, NAC, and endpoint/network telemetry.

**Q4 — Private MAC.** A registered phone uses a different MAC upon switching SSIDs. Can we conclude it was spoofed?

**Answer:** No. Private/randomized MACs are normal behavior; inspect session identity, 802.1X/MDM, owner, and timing.

**Q5 — Rogue DHCP.** A machine on a user VLAN starts emitting DHCPOFFERs while absent from the approved server list. What is the concern?

**Answer:** Signs of a **rogue DHCP server** or misconfigured lab. Check switch port, trusted uplinks, DHCP snooping, scope, client-received gateway/DNS, and impact; execute runbook.

**Q6 — DAI.** Why can enabling DAI on a server VLAN with static IPs without preparing bindings cause an outage?

**Answer:** DAI may rely on DHCP snooping bindings; static-IP hosts lack dynamic bindings and **legitimate ARPs get dropped**. Configure static bindings or suitable mechanisms and test first.

**Q7 — Same IP, two machines.** IP `192.0.2.40` was leased to MAC-A in the morning and MAC-B in the afternoon. Firewall logs store only source IP. Can both events be attributed to MAC-A?

**Answer:** No. Check **timestamps, lease windows, VRF/VLAN, NAT, and connection logs**. IP reuse breaks naive IP-only attribution.

**Q8 — One MAC, two ports.** A MAC appears on port 5 at 09:00 and port 8 at 10:00. Is it definitely MAC spoofing?

**Answer:** No. Could be port move, roaming, failover, or topology; check **time gap**, switch MAC-move events, and NAC sessions.

**Q9 — RADIUS and DHCP.** Why can a client with a DHCPACK still be isolated in a remediation VLAN?

**Answer:** DHCPACK only provides IP settings. **NAC/802.1X, firewalls, and segmentation** govern resource access. New hosts may only reach onboarding services.

**Q10 — False positives.** A system newly starts ingesting DHCP logs today and flags 300 "brand-new devices." What should you do?

**Answer:** Inspect **historical coverage and newly enabled feeds**. "First seen" on a new collector does not equal first appearance on the network; reconcile CMDB/NAC/EDR and set warm-up windows.

**Q11 — Confidence.** A single flow record shows an IP absent from inventory. Is that enough to shut down a switch port?

**Answer:** Not yet. The IP could be reused, NATted, or missing a mapping. Locate port/VLAN, DHCP/ND, NAC/EDR, and evaluate risk per policy.

**Q12 — Cloud autoscaling.** Every day a cluster spawns hundreds of pods with new IPs. Should one physical asset be created per IP?

**Answer:** No. Track **pod/workload identity, namespace, deployment, node, and cloud resource ID**; short-lived IPs are an attribute, not proof of hundreds of new physical machines.

## 19. Deployment and Acceptance Checklist

- [ ] Defined "new" clearly across **asset, network interface, session, workload, zone, or IP**.
- [ ] Cataloged **DHCPv4/v6 servers, relays, scopes, VLANs/VRFs, SSIDs, APs, switches, and cloud networks** in scope.
- [ ] Collected DHCP events including type, client identifier, MAC/DUID/IAID per version, IP/prefix, timestamp, and source.
- [ ] Added switch FDB/port, ARP/ND, WLC, NAC/RADIUS, IPAM/CMDB, EDR, and flows where feasible.
- [ ] Covered **static IPv4, IPv6 SLAAC/privacy, DHCPv6, dual-stack, and ephemeral workloads**.
- [ ] Captured **site/VRF/VLAN** and time windows; avoided merging identical IPs across domains.
- [ ] Prioritized correlation on verified identity over self-reported MAC/IP.
- [ ] Handled MAC randomization, roaming, DHCP renew/reuse, switch MAC moves, and VM cloning.
- [ ] Pipeline includes event IDs, UTC event time, ingestion time, deduplication, late events, and source health.
- [ ] Distinguished unknown candidate, pending onboarding, authorized new, and confirmed unauthorized.
- [ ] Alerts include asset/zone/port, evidence, confidence, severity, owner, policy, and recommended action.
- [ ] DHCP snooping, DAI, IP Source Guard, and RA/DHCPv6 protections designed **per topology**, never enabled blindly.
- [ ] NAC/802.1X places unknown devices into low-privilege zones; enforcement verified at PEPs.
- [ ] Runbooks ready for investigation, port-block approval/rollback, rogue DHCP response, and incident handling.
- [ ] Protected personal data and logs with RBAC/retention, clock sync, and log integrity checks.
- [ ] Tracked telemetry coverage, false positives, inventory match rate, rogue events, and policy enforcement.
- [ ] Tested via synthetic data / authorized labs without introducing unauthorized devices into production.
- [ ] Workflows established for owner registration, zone approval, entitlement changes, and asset retirement.

## 20. References

- [RFC 2131 — Dynamic Host Configuration Protocol](https://www.rfc-editor.org/rfc/rfc2131): DHCPv4, leases, state transitions, and server/client messages.
- [RFC 2132 — DHCP Options and BOOTP Vendor Extensions](https://www.rfc-editor.org/rfc/rfc2132): standard DHCPv4 options.
- [RFC 3046 — DHCP Relay Agent Information Option](https://www.rfc-editor.org/rfc/rfc3046): Option 82 and relay behavior.
- [RFC 4361 — Node-Specific Client Identifiers for DHCPv4](https://www.rfc-editor.org/rfc/rfc4361): representing DHCPv4 client identifiers via DUID/IAID.
- [RFC 8415 — Dynamic Host Configuration Protocol for IPv6 (DHCPv6)](https://www.rfc-editor.org/rfc/rfc8415): DHCPv6, DUID, IA, relays, and allocation methods.
- [RFC 4861 — Neighbor Discovery for IP version 6](https://www.rfc-editor.org/rfc/rfc4861): RAs and Neighbor Discovery.
- [RFC 4862 — IPv6 Stateless Address Autoconfiguration](https://www.rfc-editor.org/rfc/rfc4862): SLAAC and duplicate address detection.
- [RFC 8981 — Temporary Address Extensions for Stateless Address Autoconfiguration in IPv6](https://www.rfc-editor.org/rfc/rfc8981): temporary IPv6 addresses for privacy.
- [RFC 5227 — IPv4 Address Conflict Detection](https://www.rfc-editor.org/rfc/rfc5227): IPv4 conflict detection with ARP.
- [RFC 6105 — IPv6 Router Advertisement Guard](https://www.rfc-editor.org/rfc/rfc6105) and [RFC 7113 — Implementation Advice for IPv6 RA-Guard](https://www.rfc-editor.org/rfc/rfc7113): mitigating unauthorized RAs and implementation caveats.
- [RFC 7610 — DHCPv6-Shield: Protecting against Rogue DHCPv6 Servers](https://www.rfc-editor.org/rfc/rfc7610): filtering unauthorized DHCPv6 servers.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity/resource-based access without trusting network location alone.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): asset, access, boundary, and audit control families.
- **IEEE 802.1X:** port-based network access control with supplicant/authenticator authentication and authentication servers.

**Takeaway:** Tracking newly appearing devices is a **contextual identification challenge**, not simple IP or MAC counting. DHCP/IPAM provides allocation history, while **switches, Wi-Fi, ARP/ND, NAC/RADIUS, endpoints, and cloud inventories** verify live presence and identity. A trustworthy system must **handle IP reuse, MAC randomization, IPv6 SLAAC, static IPs, and telemetry gaps** before raising alerts or isolating devices within authorized boundaries.
