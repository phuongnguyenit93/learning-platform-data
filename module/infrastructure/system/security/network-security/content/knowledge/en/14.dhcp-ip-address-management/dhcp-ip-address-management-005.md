# DHCP Snooping

**DHCP snooping** is a security feature commonly deployed on Layer-2 switches or supporting network switches to **inspect and control DHCP messages traversing designated ports**. Its primary objective is to prevent a device on a user-facing port from acting as an **unauthorized DHCP server** (*rogue DHCP server*) and distributing bogus network configuration to other hosts.

Beyond filtering DHCP messages, many DHCP snooping implementations also build an **IP–MAC–VLAN–port–lease binding table** (*DHCP snooping binding table*). This table can feed other controls such as **Dynamic ARP Inspection (DAI)** and **IP Source Guard**, helping curb certain address-spoofing and lateral-movement behaviors inside the internal network.

Within the **SECURITY_NETWORK_SECURITY** module, DHCP snooping protects the **endpoint access boundary**. It complements VLAN segmentation, firewalls, VPNs, IDS/IPS, network access authentication, DNS protection, Wi-Fi controls, and cloud policies. However, **DHCP snooping does not encrypt DHCP, does not cryptographically authenticate DHCP servers, and does not replace protecting the address-allocation infrastructure itself**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how DHCPv4 allocates addresses via **Discover–Offer–Request–ACK (DORA)**.
2. Describe why rogue DHCP can cause outages or divert traffic through unintended gateways/DNS.
3. Distinguish **trusted ports** and **untrusted ports** in DHCP snooping without confusing them with VLANs or user authentication states.
4. Explain how switches inspect DHCP messages and create, update, and purge bindings.
5. Understand the relationships among DHCP snooping, **DHCP relay**, **Option 82**, **DAI**, and **IP Source Guard**.
6. Design port/VLAN layouts for employee, guest, and IoT networks, accurately mapping paths to DHCP servers.
7. Build policies, logging, test cases, and rollback plans that avoid disrupting IP allocation.
8. Recognize limitations regarding **static IPs, DHCPv6, IPv6 Router Advertisements, virtual networks, Wi-Fi, and cloud**.

## 2. Reviewing DHCPv4 Before Discussing Security

**Dynamic Host Configuration Protocol (DHCP)** automates distributing network parameters to clients. For DHCPv4, this typically includes an IPv4 address, subnet mask, default gateway, DNS resolvers, lease duration, and other options.

When a client lacks an IPv4 address and a server can serve its request, the process is normally described as **DORA**:

| Step | Message | Meaning |
| --- | --- | --- |
| 1 | **DHCPDISCOVER** | Client locates available DHCP servers |
| 2 | **DHCPOFFER** | Server proposes an address and configuration parameters |
| 3 | **DHCPREQUEST** | Client requests the chosen address/offer |
| 4 | **DHCPACK** | Server confirms allocation and lease duration |

~~~mermaid
sequenceDiagram
    participant C as DHCP client
    participant S as Authorized DHCP server
    C->>S: DHCPDISCOVER
    S-->>C: DHCPOFFER
    C->>S: DHCPREQUEST
    S-->>C: DHCPACK
    Note over C: Configure IPv4, gateway, DNS, and lease
~~~

DHCPv4 primarily uses **UDP 67 on the server** and **UDP 68 on the client**. Initial exchanges may use broadcast; during lease renewal, client and server may communicate via unicast. With a **DHCP relay**, server–relay traffic can use UDP 67 on both ends. Thus, never describe every DHCP packet as necessarily broadcast or using identical source/destination port pairs.

Beyond DORA, other messages and cases exist:

- **DHCPNAK:** server rejects a request or signals invalid configuration.
- **DHCPRELEASE:** client notifies that it is relinquishing its lease; depending on the switch, this may trigger binding updates.
- **DHCPDECLINE:** client reports an issue with an offered address.
- **DHCPINFORM:** client already holding an address requests additional configuration parameters.
- **Lease renewal (renew/rebind):** does not necessarily repeat full Discover–Offer–Request–ACK.

**Key takeaway:** obtaining an IP address does not prove a host received parameters from an authorized DHCP server. DHCP snooping is designed to enforce access-path controls before untrusted parameters reach clients.

## 3. What Is a Rogue DHCP Server and Why Is It Dangerous?

A **rogue DHCP server** is any device or software issuing DHCP parameters to clients **without authorization from the network owner**. It can arise from misconfiguration—such as an employee plugging a home router with DHCP enabled into an office drop—or from deliberate attempts to corrupt other hosts' network configuration.

An unauthorized DHCP server can distribute:

- Addresses from an unsuitable subnet, breaking legitimate service reachability.
- An unintended **default gateway**, potentially altering traffic paths.
- An unapproved **DNS resolver**, corrupting name resolution or enabling query monitoring in certain scenarios.
- Other DHCP options inconsistent with network administration policies.

If a client accepts bogus configuration, outcomes include **loss of connectivity**, reaching wrong services, or traffic traversing an unapproved component. However, an anomalous DNS/gateway record **does not by itself prove an attack**: misconfiguration on an authorized device can produce identical symptoms.

### 3.1. Why Can Clients Accept Unwanted Offers?

During DHCPv4 discovery, clients generally lack application-layer server authentication. On an uncontrolled Layer-2 network, multiple servers can hear Discover and emit Offers. Clients select among offers depending on implementation and session state.

DHCP snooping does not try to "make the real server answer faster"; it **filters DHCP messages by ingress switch port** so user-facing ports cannot act as paths supplying DHCP server replies.

### 3.2. Related Threats

| Scenario | Objective or Consequence | How DHCP Snooping Helps |
| --- | --- | --- |
| Home router serves DHCP onto employee VLAN | Supplies wrong gateway/DNS, breaks connectivity | Drops server-origin DHCP from untrusted ports |
| Device intentionally emits spoofed Offer/ACK | Alters client configuration | Reduces chance of rogue server replies reaching other hosts |
| Client floods invalid or abnormal DHCP requests | Loads server/switch, potentially exhausting pools | **Rate limits / inspection** help, though they cannot block all pool exhaustion |
| Host statically assigns duplicate or spoofed IP | Conflicts, IP spoofing | DHCP snooping **does not block this alone**; requires IP Source Guard/DAI, NAC, or extra controls |
| Device sends unauthorized IPv6 Router Advertisements | IPv6 clients adopt unintended gateway/prefix | DHCPv4 snooping **does not address this**; requires RA Guard and IPv6 controls |

**DHCP snooping is an access-network risk-reduction control, not a catch-all detector/mitigator for all malicious L2/L3 activity.**

## 4. Trusted Ports vs. Untrusted Ports

The core concept of DHCP snooping is classifying **ingress ports** on a switch.

### 4.1. Untrusted Port

An **untrusted port** is typically a port connecting end-user devices such as laptops, printers, IoT devices, or guest gear. This port may send client-role DHCP messages per policy, but is **not permitted to inject authoritative DHCP server messages** into the network.

For example, a DHCPOFFER or DHCPACK **entering the switch from a user access port** can be dropped by DHCP snooping. The exact list of inspected or dropped messages depends on vendor and configuration.

### 4.2. Trusted Port

A **trusted port** is configured to permit **server-side DHCP messages or valid relay paths**. Examples include:

- A port directly connected to an approved DHCP server.
- An uplink toward a distribution switch/router hosting a DHCP relay.
- An uplink receiving DHCP server traffic from infrastructure per verified topology.

**Trusted does not mean unconditionally safe.** If a rogue DHCP source enters along an already-trusted path, snooping on that switch cannot stop it. Only mark ports trusted after verifying the path and securing the uplinks themselves.

### 4.3. Edge Cases Requiring Careful Assessment

A trunk port does not automatically have to be trusted; an access port is not universally untrusted in every system. Classification must depend on **the peer device's role, VLANs, DHCP message direction, and where snooping is enforced**.

For example, a trunk connecting a multi-SSID/VLAN access point carries client traffic and should not receive DHCP-server trust merely because it is a trunk. Conversely, an access switch's uplink to a distribution switch running DHCP relay may need trust to receive server replies per design.

## 5. How Does DHCP Snooping Operate on a Switch?

Typical processing model:

1. Administrators enable DHCP snooping globally/on the switch and **specify protected VLANs**.
2. Classify each relevant port as trusted or untrusted matching actual DHCP paths.
3. When a DHCP message enters the switch, the device evaluates **VLAN, ingress port, message type, and supported validation fields**.
4. Server-origin messages arriving on **untrusted ports** can be dropped and recorded in counters/logs.
5. Valid exchanges proceed to the DHCP server/relay and back to the client.
6. The switch learns valid allocation metadata, updates the **binding table**, and manages lease expiry and state transitions.

~~~mermaid
flowchart TD
    A["DHCP packet enters switch"] --> B{"DHCP snooping enabled on this VLAN?"}
    B -->|No| N["Normal switching policy"]
    B -->|Yes| C["Inspect ingress port, DHCP message type, and checks"]
    C --> D{"Server-origin message on untrusted port?"}
    D -->|Yes| X["Drop / counter / log per support"]
    D -->|No| E{"Message valid per policy?"}
    E -->|No| Y["Drop or handle per vendor mechanism"]
    E -->|Yes| F["Forward per DHCP/relay topology"]
    F --> G{"Allocation data to update binding?"}
    G -->|Yes| H["Create/update IP–MAC–VLAN–Port–Lease"]
    G -->|No| I["Keep current state or await next step"]
~~~

This diagram shows **conceptual logic only**. How message types are categorized, how bindings are learned, MAC/`chaddr` checks, Option 82 handling, timeouts, and logging vary across hardware platforms. Do not use this diagram to assume every switch shares identical defaults or evaluation order.

### 5.1. Commonly Protected Packet Types

DHCP snooping focuses especially on server-side messages such as **OFFER, ACK, and NAK** arriving on unauthorized ports. Some implementations also inspect **RELEASE, DECLINE, REQUEST**, consistency between Ethernet source MAC and DHCP client hardware fields, rate limits, and binding validity.

**Do not assume all DHCP messages on untrusted ports are dropped.** Client ports must be allowed to send valid client DHCP requests so hosts can obtain IPs.

### 5.2. Does DHCP Snooping Depend on VLANs?

Many switches enforce snooping **per specific VLAN** combined with per-interface trust state. Enabling the feature globally while forgetting target VLANs leaves actual traffic unprotected. Conversely, enabling it on a VLAN without mapping the DHCP path can break address allocation.

Always audit the full **VLAN–interface–trust–relay/server path** matrix rather than checking a single global enable line.

## 6. Example Access-Switch Defense Architecture

Suppose an office has **VLAN 10** for employees, **VLAN 20** for guest Wi-Fi, and **VLAN 30** for IoT. An approved DHCP server sits in the infrastructure zone; a DHCP relay on the distribution switch/router serves the required VLANs.

~~~mermaid
flowchart TD
    DHCP["Authorized DHCP server"] <--> R["Distribution / DHCP relay"]
    R <--> |"Uplink receiving valid DHCP replies"| SW["Access switch: DHCP snooping VLAN 10/20/30"]
    SW --> |"Untrusted access port"| PC["Employee PC / VLAN 10"]
    SW --> |"Untrusted trunk per policy"| AP["Wi-Fi AP: Guest SSID / VLAN 20"]
    SW --> |"Untrusted access port"| IOT["IoT / VLAN 30"]
    SW --> |"Untrusted access port"| RG["Unauthorized router sending DHCP"]
    RG -. "Rogue DHCPOFFER blocked" .-> SW
~~~

On this access switch:

| Connection | Relevant VLANs | Role | Expected Trust |
| --- | --- | --- | --- |
| Uplink to distribution with relay | 10, 20, 30 | Path receiving valid DHCP server messages | **Trusted** per verified topology |
| Employee workstation port | 10 | DHCP client | **Untrusted** |
| Guest AP port | 20 | Forwards Wi-Fi client traffic | **Untrusted** unless hosting needed server/relay function |
| IoT device port | 30 | DHCP client | **Untrusted** |
| Port with mistakenly plugged home router | 10 | Could emit rogue DHCP server traffic | **Untrusted**; log and remediate device |

Suppose the router on the untrusted port emits a DHCPOFFER. The switch drops it under DHCP snooping before other clients receive the Offer. Meanwhile, DHCPOFFERs from the real DHCP server arriving over the designated trusted uplink reach the client.

**Never blindly trust all uplinks/trunks:** if an uplink leads to another access switch with unprotected user ports, a rogue DHCP server could still enter from that direction. Maintain an end-to-end trust chain from access to distribution.

## 7. DHCP Snooping Binding Table

Beyond blocking rogue servers, DHCP snooping records mappings among IP addresses, MACs, and attachment ports.

Example **simulated** binding table:

| VLAN | Assigned IPv4 | Simulated Client MAC | Ingress Port | Remaining Lease |
| ---: | --- | --- | --- | --- |
| 10 | 192.0.2.21 | 02:00:00:00:10:21 | Gi1/0/4 | 3,200 seconds |
| 10 | 192.0.2.22 | 02:00:00:00:10:22 | Gi1/0/5 | 3,500 seconds |
| 20 | 198.51.100.31 | 02:00:00:00:20:31 | Gi1/0/10 | 1,200 seconds |
| 30 | 203.0.113.41 | 02:00:00:00:30:41 | Gi1/0/16 | 5,000 seconds |

The three ranges **192.0.2.0/24**, **198.51.100.0/24**, and **203.0.113.0/24** are reserved for documentation, **not private IPv4 ranges to deploy verbatim internally**. In real deployments, use appropriate private ranges (e.g., RFC 1918) and approved IPAM policies.

### 7.1. When Is a Binding Created?

Many devices learn bindings after observing valid DHCPv4 allocation exchanges, particularly **DHCPACK** arriving on permitted paths. Exact timing, client identity fields, relay handling, and stored columns vary by implementation.

A binding typically records:

- VLAN or L2 domain where the client connects.
- Port/interface where the client was observed.
- Client IPv4 address.
- MAC address or related identifier.
- Lease duration and binding type (dynamic vs. statically configured, if supported).

### 7.2. When Bindings Change or Expire

When clients renew leases, move ports, change VLANs, or let leases expire, the binding table updates per vendor mechanics. Some switches allow **persisting the binding database to non-volatile storage** to reduce state loss across reboots.

If bindings are lost while clients retain previously leased IPs, **DAI or IP Source Guard relying on bindings** may drop legitimate traffic. Plan binding persistence, re-learning windows, DHCP lease synchronization, and handling of active hosts after switch restarts.

### 7.3. Devices Using Static IPs

Devices configured with static IPs **have no DHCP lease** for the switch to learn dynamically. If DAI/IP Source Guard relies exclusively on dynamic DHCP snooping bindings, printers, cameras, servers, or gateways using static IPs can lose connectivity.

Depending on hardware and port roles, you may need **static bindings, ARP ACLs, exception policies, or separate controls**. Keep every exception asset-scoped, recorded in IPAM, and assigned to an owner.

## 8. Relationship to Dynamic ARP Inspection and IP Source Guard

DHCP snooping is frequently paired with two other protections, though they are **not the same mechanism**.

### 8.1. Dynamic ARP Inspection (DAI)

**DAI** inspects ARP packets to curb IP–MAC spoofing (*ARP spoofing / ARP poisoning*) on protected VLANs. It validates ARP against the **DHCP snooping binding table** and, depending on device, ARP ACLs or static lists.

If a client emits an ARP claiming an IP inconsistent with trusted bindings, DAI can drop and log it. However, DAI **does not protect IPv6 Neighbor Discovery**, since IPv6 uses a different protocol and message set.

### 8.2. IP Source Guard

**IP Source Guard** restricts source traffic on an access port, typically filtering by source IPv4 address and optionally MAC/VLAN/binding. Its goal is to prevent hosts on a port from transmitting with source addresses inconsistent with recorded assignments.

This enforces control **after the client obtains an IP**, unlike DHCP snooping blocking rogue server Offers. Exact inspection criteria and IPv4/IPv6 coverage depend on platform.

### 8.3. Role Comparison

| Control | Primary Objective | Data Source | Notes |
| --- | --- | --- | --- |
| **DHCP snooping** | Block rogue DHCP servers and learn bindings | DHCP messages, ingress port, VLAN | Mainly used for DHCPv4 in baseline deployments |
| **DAI** | Validate ARP IP–MAC mappings | DHCP bindings or ARP ACLs | Must accommodate static IPs; does not cover IPv6 NDP directly |
| **IP Source Guard** | Constrain source IP/MAC on port | Bindings or static config | Losing bindings can disrupt connectivity |
| **802.1X / NAC** | Control network identity/admission | Identity, device posture, policy | Does not automatically detect all rogue DHCP servers |
| **Firewalls/segmentation** | Control inter-VLAN and inter-zone flows | Source, destination, service, policy | Does not replace L2 DHCP filtering |

A **layered defense** can combine 802.1X/NAC for VLAN admission, DHCP snooping for DHCP integrity, DAI/IP Source Guard for port-level anti-spoofing, and firewalls to restrict inter-zone traffic.

## 9. DHCP Relay, Option 82, and Items to Verify

### 9.1. DHCP Relay

Client DHCP broadcasts normally do not cross routers to other subnets. A **DHCP relay** receives requests on the client network and forwards them to an off-subnet DHCP server, carrying metadata so the server identifies which network needs an IP.

In DHCPv4, the **`giaddr`** field indicates the relay's network/gateway address. Server replies return via the relay path and are forwarded to the client accordingly.

**DHCP snooping on access switches** must recognize which uplinks lead to valid relays/servers. An Offer arriving from a relay on an interface left untrusted will be dropped, preventing all clients on that VLAN from obtaining IPs even though the server is healthy.

### 9.2. DHCP Option 82

**Option 82 (Relay Agent Information Option)** can supply access-location metadata—such as **circuit ID** or **remote ID**—so servers/relays enforce port- or circuit-based allocation policies.

Some snooping switches **insert Option 82 into client DHCP requests** before forwarding to relays/servers. Intermediate devices may inspect, preserve, replace, or strip Option 82 depending on policy.

Operational pitfalls to check:

- Server rejects or mishandles Option 82, causing clients to receive no Offer/ACK.
- Switch drops requests already carrying Option 82 on untrusted ports under default vendor behavior.
- Multiple relay/snooping tiers insert or rewrite Option 82 inconsistently.
- Option 82 circuit/port mappings break when topology or trunking changes.

**Do not assume Option 82 must be enabled on every switch.** Verify the exact relay path, server policy, device support, and DHCP failover behavior. Some platforms require explicit Option 82 and trust-state configuration; consult actual vendor documentation.

## 10. DHCP Rate Limiting and Resource-Exhaustion Protection

Many switches support **DHCP snooping rate limiting** on designated ports. When DHCP packet rates exceed thresholds or violate policy, the switch may drop packets, log events, or place the port into a restricted/error-disabled state depending on product.

**Goal:** curb abnormal client DHCP floods and protect both switches and DHCP servers from certain overload scenarios.

**Do not treat rate limiting as a guarantee against all DHCP starvation.** Attackers can span multiple sources, multiple ports, or stay below thresholds. Legitimate traffic can also surge simultaneously after power outages when hundreds of hosts boot together.

### 10.1. Why Thresholds Cannot Be Picked Arbitrarily

| Port or Device | Traffic Pattern | Design Consideration |
| --- | --- | --- |
| Single workstation port | Minimal DHCP requests normally | Baseline-derived threshold works well |
| IP phone daisy-chained to PC | Multiple legitimate DHCP clients | Do not assume one port equals one machine |
| Access point port | Many Wi-Fi clients share uplink | Overly low limit can starve wireless guests of IPs |
| Inter-switch trunk | Aggregates multiple VLANs/sources | Never apply single-PC port thresholds |
| Site-wide reboot events | Simultaneous renewals/discoveries | Leave headroom for legitimate bursts |

If hardware **err-disables ports** on rate-limit violations, maintain clear recovery runbooks and monitoring. An overly sensitive threshold can blackhole an entire AP or multi-host uplink.

## 11. Vendor-Neutral Deployment Policy

The YAML below expresses design intent; **it is not directly applicable CLI syntax for Cisco, Juniper, Aruba, Huawei, or any specific switch**:

~~~yaml
dhcpSnoopingPolicy:
  name: campus-access-protection
  purpose: prevent-unauthorized-dhcp-service
  enabledVlans: [10, 20, 30]
  interfaces:
    - name: uplink-to-distribution
      role: approved-dhcp-server-or-relay-path
      trust: trusted
      vlans: [10, 20, 30]
    - name: employee-access
      role: client-facing
      trust: untrusted
      vlans: [10]
    - name: guest-access-point
      role: client-traffic-trunk
      trust: untrusted
      vlans: [20]
    - name: iot-access
      role: client-facing
      trust: untrusted
      vlans: [30]
  controls:
    blockUnauthorizedServerReplies: true
    inspectClientIdentifiersWhereSupported: true
    option82: review-relay-and-server-compatibility
    rateLimits: derive-from-port-role-and-baseline
  bindings:
    learnFromApprovedDhcpLeases: true
    retainAcrossRestartIfSupported: true
    manageStaticIpExceptions: true
  observability:
    recordDropsAndViolations: true
    monitorBindingTable: true
    monitorDhcpLeaseSuccess: true
  changeControl:
    requireApproval: true
    verifyRollback: true
    testAllProtectedVlans: true
~~~

When translating into device configuration, verify exact **default trusted/untrusted states**, per-VLAN activation, DHCP message classification, packet rate thresholds, binding persistence, Option 82 behavior, and violation actions. These behaviors **are not uniform across vendors and switch models**.

### 11.1. Never Weaken Security to "Fix" DHCP Failures

When users lose IP allocation after enabling snooping, **do not immediately mark every port trusted**. Doing so restores traffic while nullifying protection.

Instead, trace valid Offer/ACK paths, verify uplink trust, confirm snooping VLANs, inspect `giaddr`/Option 82 and drop logs, and grant trust strictly to the required ports or paths.

## 12. DHCP Snooping Design and Rollout Workflow

### Step 1 – Inventory Network and Ownership

List VLANs, access/distribution switches, DHCP servers, DHCP relays, routers, APs, DHCP failover pairs, dynamic subnets, and static-IP assets. Record change owners and outage contacts.

### Step 2 – Map Actual DHCP Paths

For each VLAN, trace where clients send Discover, which port receives Offer/ACK, where relays reside, which zone hosts the DHCP server, and any redundant paths. Never assume every DHCP server connects directly to the access switch.

### Step 3 – Assign Trusted and Untrusted Per Port

Trust **only ingress ports expected to receive legitimate server-side DHCP messages**. User ports, client-serving AP ports, IoT ports, and conference rooms are normally untrusted unless hosting an approved server/relay.

### Step 4 – Identify VLANs and Dependencies

Select target VLANs, inspect trunks, VLAN tagging, link aggregation, private VLANs, or related L2 features. Verify DHCP servers/relays and Option 82 policies are compatible with the planned configuration.

### Step 5 – Prepare Monitoring and Recovery Paths

Back up current configs, trust states, and binding tables via approved methods; verify out-of-band management access or rollback procedures in case a change cuts management IP connectivity.

### Step 6 – Pilot in a Narrow Scope

Start on a controlled VLAN and small port group, monitoring new allocations, renewals, and static-IP hosts. Avoid enabling broad rate limiting, DAI, and IP Source Guard simultaneously before isolating fault sources.

### Step 7 – Validate with Positive and Negative Tests

Verify both that **legitimate DHCP succeeds** and **unauthorized servers are blocked** inside an isolated lab. Establish clear logging and evidence plans without disrupting shared production networks.

### Step 8 – Expand, Document Exceptions, and Review

Roll out across access switches/VLANs as tests pass. Audit trusted interfaces whenever patching cables, swapping switches, moving relays, or adding APs; monitor err-disabled ports, stale bindings, and IP acquisition failures.

## 13. Observability, Logs, and Operational Metrics

DHCP snooping must be **verified via live runtime state**, not merely a "feature enabled" flag.

| Data Source | Information to Track | Significance |
| --- | --- | --- |
| Switch DHCP snooping counters | Dropped DHCP messages by reason/port/VLAN | Identifies rogue servers or misconfiguration |
| Trust configuration | List of trusted/untrusted ports and enabled VLANs | Detects unintended port trust |
| Binding table | IP, MAC, port, VLAN, lease, binding type | Verifies lease learning and DAI/IPSG dependencies |
| DHCP server logs | Discover, Offer, Request, Ack, Nak, pool errors | Separates server non-receipt from switch-dropped replies |
| Relay logs/config | `giaddr`, Option 82, target server addresses | Isolates multi-subnet relay faults |
| DHCP success metrics | IP acquisition latency, failure rate, lease renewal rate | Measures real client impact |
| NAC/Wi-Fi/switch logs | Port migration, AP client count, err-disable events | Diagnoses endpoint changes and false positives |
| ARP/DAI/IPSG violations | IP–MAC binding mismatches | Assesses whether dependent controls cause drops |

### 13.1. Simulated Log Event

~~~json
{
  "timestamp": "2026-11-28T14:15:00+07:00",
  "device": "access-switch-lab-01",
  "event": "dhcp_snooping_drop",
  "vlan": 10,
  "ingress_port": "Gi1/0/18",
  "port_trust": "untrusted",
  "dhcp_message_type": "DHCPOFFER",
  "decision": "drop",
  "reason": "server-origin-message-on-untrusted-port",
  "affected_clients_verified": false,
  "data_source": "synthetic-training-event"
}
~~~

This event shows the switch **dropped a DHCPOFFER on an untrusted port**. It does not prove malicious intent: it could be an accidentally connected router or a device on the wrong port. Investigate port location, asset inventory, MAC/LLDP if available, and responsible owner.

### 13.2. Investigation Checklist When Clients Fail to Get an IP

1. Does the client have valid link/VLAN and send DHCPDISCOVER?
2. Did the DHCP relay or server receive the request?
3. Did the server send DHCPOFFER/DHCPACK toward the right VLAN/relay?
4. Did those replies enter the switch via a **trusted port** or get dropped?
5. Did Option 82 or MAC/`giaddr` checks trigger rejection?
6. Are rate limits, err-disable, or ACLs/firewalls blocking UDP 67/68 or server–relay communication?
7. Was the binding recorded properly upon valid ACK?
8. Did the client get a lease but subsequently get blocked by DAI/IP Source Guard or a firewall?

**Separate two failure stages:** "client failed to receive DHCP config" versus "client has an IP but cannot reach the network." They typically require telemetry from different layers.

## 14. Testing DHCP Snooping in a Safe Lab

Test only on switches/VLANs, DHCP servers, and clients **you own and are authorized to manage**, keeping experimental DHCP servers off shared production networks.

### 14.1. Minimal Lab Topology

- A switch supporting DHCP snooping with a test VLAN.
- An **authorized** simulated DHCP server behind a trusted port.
- A client host requesting an address on an untrusted port.
- A second lab host capable of acting as a DHCP server to test untrusted scenarios inside an **isolated network**, never connected to real user networks.
- Telemetry collection for configs, counters, and binding tables.

There is no need to generate high-volume DHCP floods to validate rogue-server blocking. A few controlled test exchanges suffice to verify paths and policy.

### 14.2. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| T-01 | Client on snooping-enabled VLAN requests lease from authorized server | Receives policy-compliant IP, gateway, and DNS |
| T-02 | Client renews lease across approved relay/uplink | Lease renewal succeeds; binding updates appropriately |
| T-03 | Lab host sends Offer from untrusted port in isolated VLAN | Unauthorized Offer dropped; counter or log increments |
| T-04 | Authorized server on trusted port sends Offer/ACK | Not falsely filtered by snooping |
| T-05 | Static-IP device communicates under DAI/IPSG | Operates via static binding or approved policy |
| T-06 | Test AP serves multiple legitimate DHCP clients | Not falsely rate-limited into losing IPs |
| T-07 | Lab uses Option 82 through DHCP relay | Server accepts; client receives lease and accurate source tracking |
| T-08 | Switch reboots in lab with binding persistence | Binding recovery/re-learning matches plan without prolonged outage |
| T-09 | VLAN outside snooping scope | Recognized as unprotected; never reported as security PASS |

Record **device, port, VLAN, timestamp, policy version, IP acquisition result, counters, and unintended side effects** for each test.

### 14.3. Forming Conclusions

**"DHCP snooping enabled"** is merely a configuration state. **"Defense active"** requires evidence that Offers/ACKs from untrusted ports are blocked **and** Offers/ACKs from authorized servers still reach clients across designated VLANs/ports. If DAI/IPSG are used, also verify bindings and uninterrupted valid traffic.

## 15. DHCP Snooping, IPv6, and Non-Equivalent Mechanisms

### 15.1. DHCPv4 Is Not DHCPv6

DHCPv4 and DHCPv6 differ in message types, UDP ports, server/relay discovery, and how clients apply settings. DHCPv6 typically uses **UDP 546 (client)** and **UDP 547 (server/relay)**. A switch feature labeled **DHCP snooping** may support DHCPv4 only or require separate DHCPv6 Guard/Snooping features.

**Never assume enabling DHCPv4 snooping protects DHCPv6.** Verify DHCPv6 Guard/Snooping support and trusted ports in product documentation.

### 15.2. Router Advertisements in IPv6

In IPv6, clients commonly receive prefix and default-router details via **Router Advertisements (RA)** over ICMPv6, often using **SLAAC**. A device emitting unauthorized RAs introduces a threat distinct from rogue DHCPv4.

Appropriate mitigations include **RA Guard**, DHCPv6 Guard, NDP controls, or network-device authentication per platform capabilities. **DHCPv4 snooping does not block spoofed RAs.**

### 15.3. IPv6 Privacy and Static Addresses

IPv6 hosts can use SLAAC, DHCPv6, or static addresses depending on policy. Therefore, a DHCPv4 binding table cannot serve as the source of truth for a host's IPv6 mappings.

## 16. DHCP Snooping in Wi-Fi, VPN, Cloud, and Hybrid Networks

### 16.1. Wi-Fi and Access Points

Many wireless clients can enter a switch through **a single AP uplink**. One physical port may represent dozens of hosts across one or multiple VLANs. You must:

- Determine where DHCP broadcasts/relays actually traverse (AP local bridge, controller, or tunnel).
- Set trust based on **port role and server path**, never trusting all APs blindly.
- Size rate limits for actual client counts and simultaneous renewal spikes.
- Verify client isolation, VLAN mapping, 802.1X/NAC, and Wi-Fi controller logs.

If an AP tunnels client traffic to a wireless controller, DHCP snooping on the AP's access switch **may not observe unencrypted client DHCP frames**. Enforce controls where traffic exits the tunnel or via equivalent controller features.

### 16.2. VPN

Many VPNs assign tunnel addresses via proprietary/protocol-specific mechanisms rather than DHCPv4 broadcasts traversing an access switch. Thus LAN DHCP snooping **does not protect VPN client IP assignment**. Inspect VPN gateways, address pools, access permissions, pushed DNS, and session logs.

### 16.3. Cloud VPC/VNet

In cloud environments, DHCP or address assignment is typically handled by the provider's infrastructure; customers cannot necessarily configure physical-switch trust ports. Never equate cloud security groups, network ACLs, or subnets with access-layer DHCP snooping.

Protection depends on the cloud model: DHCP option sets, route tables, network policies, IAM, IP allocation logs, and provider-supported source/destination checks.

### 16.4. IP Address Management (IPAM)

**IPAM** manages address blocks, subnets, reservations, allocation history, and asset ownership. DHCP snooping **inspects and filters live DHCP traffic on the wire**—it does not replace an IPAM database.

When investigating a binding, correlate IP addresses with DHCP leases, switch port info, VLANs, and IPAM to avoid misidentifying assets. IPAM entries can lag or represent intended assignments; never rely on a single source as absolute proof of device identity.

## 17. Analysis Scenario: Hosts Receive No IPs After Enabling Snooping

An enterprise enables DHCP snooping on **VLAN 10** on access switches. Afterward, multiple employee workstations fail to obtain addresses. Administrators observe the DHCP server still receives relayed requests and sends Offers.

### 17.1. Plausible Hypotheses

- The access switch uplink toward distribution/relay is left **untrusted**, dropping valid Offers/ACKs.
- Snooping is enabled on the wrong VLAN or trust was applied to the wrong interface/trunk.
- The switch inserts Option 82, which the DHCP server/relay rejects due to format or policy mismatch.
- Rate limiting was mistakenly set too low on the uplink or AP port, dropping valid packets.
- Firewall/ACL rules or relay/`giaddr` settings changed concurrently, unrelated to snooping itself.

### 17.2. Structured Investigation Steps

1. Confirm whether affected clients share the same VLAN and access switch.
2. Compare the snooping-enablement timestamp with outage onset.
3. Inspect drop counters, drop reasons, ingress ports, and DHCP message types.
4. Trace the **actual network path** from server/relay to access switch and client.
5. Check Option 82, rate limits, and port state.
6. Test one lab client along the corrected path; observe Offer/ACK and bindings.
7. Verify post-IP connectivity, especially if DAI/IP Source Guard are also active.

### 17.3. Evidence-Based Conclusion

If logs show relayed DHCPACKs entering the uplink are dropped as untrusted-port server messages, that is concrete evidence of a **trust classification error on the authorized server path**. Fix by trusting **only the approved uplink**, never setting all user ports to trusted.

After the fix, verify both criteria: **authorized clients obtain IPs** and **DHCPOFFERs from unauthorized client ports remain blocked**. A fix that restores DHCP while letting rogue servers through fails the security requirement.

## 18. Common Mistakes and How to Avoid Them

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Enabling feature globally, forgetting VLANs | Target VLANs left unprotected | Verify enforced VLAN list |
| Marking all trunks trusted | Exposes trusted paths to rogue DHCP servers | Base trust on DHCP topology, not port type |
| Leaving server/relay uplink untrusted | Clients get no Offers/ACKs | Identify legitimate server ingress and trust exact port |
| Ignoring Option 82 behavior | DHCP dropped or wrong policy applied | Coordinate switch, relay, and server pre-rollout |
| Using PC-port rate limits on AP uplinks | Multiple Wi-Fi clients lose IP connectivity | Baseline limits by port role and client density |
| Assuming blocking rogue DHCP stops IP spoofing | Hosts can still configure spoofed static IPs | Combine with DAI, IP Source Guard, NAC, and other policies |
| Enabling DAI/IPSG without handling static IPs | Printers, cameras, servers lose connectivity | Configure controlled static bindings/exceptions |
| Not persisting/recovering bindings | Switch reboot drops legitimate traffic | Design persistence and re-learning workflows |
| Confusing DHCPv4 snooping with IPv6 security | Rogue RA/DHCPv6 left unchecked | Deploy RA Guard / DHCPv6 protections accordingly |
| Testing only that clients get IPs | Unverified whether rogue Offers are dropped | Add negative tests in isolated lab VLAN |
| Declaring malicious attack from a single drop | Misdirected investigation of users/assets | Correlate port, asset, logs, and context |
| Not reviewing after topology changes | Trusted ports no longer match server path | Enforce change management and periodic trust audits |

## 19. Self-Check Questions and Exercises

### Question 1

Why should DHCPOFFERs from a user access port generally be blocked, while DHCPDISCOVERs from that same port must be allowed?

**Hint:** Discover is a client request; Offer is a server-role reply. Clients need to request IPs, not distribute network settings to other machines.

### Question 2

Does a trusted port mean "802.1X authenticated" or "allowed into all VLANs"?

**Hint:** No. Trust here describes the port's role for **DHCP messages**; network admission and inter-zone routing are separate controls.

### Question 3

A host uses a static IP and has no DHCP snooping binding. Why could DAI or IP Source Guard block it?

**Hint:** binding-dependent policies may lack a matching entry; configure static asset declarations per platform capabilities.

### Question 4

After migrating a DHCP relay to a new distribution switch, many clients stop receiving IPs. What should you check before disabling DHCP snooping?

**Hint:** Offer/ACK path, uplink trust, VLANs, Option 82, `giaddr`, rate limits, and drop counters.

### Question 5

Why might an AP port require a different rate limit than a PC port?

**Hint:** many wireless clients share one port and may request/renew leases concurrently.

### Question 6

Does DHCPv4 snooping stop a device from emitting unauthorized IPv6 Router Advertisements?

**Hint:** No. RAs use ICMPv6; RA Guard or appropriate IPv6 controls are required.

### Question 7

Does DHCP snooping replace IPAM, firewalls, and NAC?

**Hint:** No. Snooping controls DHCP flows, IPAM administers address resources, firewalls constrain inter-zone traffic, and NAC enforces network access control.

### Paper Design Exercise

An office has three VLANs—**10 (Employees), 20 (Guest Wi-Fi), 30 (IoT)**—one DHCP relay at distribution, one DHCP server in the infrastructure zone, and two access switches. Tasks:

1. Diagram DORA from a VLAN 10 client to relay/server and back.
2. Label trusted/untrusted on uplinks, PC ports, AP ports, and IoT ports with explanations.
3. List which VLANs have DHCP snooping enabled on each switch.
4. Design at least **four tests**: valid client, renewal, rogue Offer in lab, and a static-IP/DAI check.
5. Describe the minimum binding table fields to record and how to reconcile with IPAM.
6. Specify handling for Option 82, rate limits, redundant links, and post-reboot recovery.
7. Explain why RA Guard/DHCPv6 protections remain necessary if IPv6 is enabled.

**Pass criteria:** authorized clients receive accurate addresses and settings; DHCP server messages from unauthorized ports are blocked; all exceptions and valid DHCP paths are documented, tested, and governed.

## 20. Key Takeaways

- **DHCP snooping protects DHCP allocation on the access network**, primarily by dropping unauthorized DHCP server messages entering untrusted ports.
- **Trusted/untrusted describes a port's role in DHCP policy**, not a blanket permit for all traffic or proof of device identity.
- **Enable the feature on the exact VLANs and server/relay paths**, while verifying trunks, Option 82, `giaddr`, and redundant uplinks.
- **The DHCP snooping binding table tracks IP–MAC–VLAN–port–lease mappings** and underpins DAI/IP Source Guard; plan for static IPs and binding loss.
- **Rate limits must match port role and legitimate client volume**, especially on APs/trunks, to avoid self-inflicted outages.
- **DHCPv4 snooping does not cover DHCPv6, Router Advertisements, or all IP spoofing**; pair it with IPv6 controls, NAC, firewalls, and segmentation.
- **Test both legitimate and rogue flows in an isolated lab**, monitoring drop logs, IP success rates, binding tables, and user impact.
- **Security and availability must go together:** never resolve allocation failures by blindly setting all ports to trusted.
