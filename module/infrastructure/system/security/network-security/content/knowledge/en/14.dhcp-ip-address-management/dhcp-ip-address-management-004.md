# Rogue DHCP Server: Detecting Unauthorized DHCP Servers and Protecting IP Address Allocation

In the **DHCP and IP management** chapter of the **SECURITY_NETWORK_SECURITY** module, a **rogue DHCP server** is any DHCP server or process supplying network configuration to clients **outside the scope authorized by the organization**. It may be a device plugged into the network accidentally, a misbridged virtual machine, or an entity intentionally broadcasting malicious network parameters. The impact extends beyond issuing wrong IP addresses: clients may be directed to **untrusted gateways, DNS resolvers, or network paths**, losing connectivity, leaking data, or traversing a point capable of intercepting/altering traffic.

Analyzing rogue DHCP is a classic example of defense in depth: understanding **DHCP traffic**, defining **trust boundaries at switches/APs/VLANs**, blocking unauthorized servers via **DHCP snooping and port controls**, reconciling **DHCP leases against IP address management (IPAM)**, and using logs, packet captures, and device records to investigate.

After this lesson, you will be able to:

- Describe DHCPv4 DORA, the role of DHCP relays, and the fields to inspect when multiple DHCP OFFERs appear.
- Identify the impact of rogue DHCP on IP, subnet mask, default gateway, DNS, and other options.
- Distinguish rogue DHCP from a legitimate secondary DHCP server, relay misconfigurations, IP conflicts, and rogue IPv6 Router Advertisements.
- Design controls using DHCP snooping, trusted/untrusted ports, segmentation, NAC, and IPAM configuration management.
- Gather evidence to identify **which server issued the lease**, **which physical device sent the packet**, and **which clients were affected** without causing widespread disruption.
- Build preventive, detective, and recovery test suites for enterprise, Wi-Fi, VPN, or cloud/hybrid environments.

## 1. How Does Normal DHCP Operate?

**DHCP (Dynamic Host Configuration Protocol)** automatically distributes network configuration so workstations do not require manual entry upon every connection. For IPv4, DHCP typically supplies an IPv4 address, subnet mask, lease duration, default router, DNS resolver, and organization-specific options. DHCPv4 uses **UDP/67 on the server** and **UDP/68 on the client**.

### 1.1. DORA: Discover → Offer → Request → Acknowledge

~~~mermaid
sequenceDiagram
    participant C as Client joining VLAN 20
    participant S as Authorized DHCP server
    C->>S: DHCPDISCOVER (find server)
    S-->>C: DHCPOFFER (propose IP, lease, options)
    C->>S: DHCPREQUEST (select offer / request IP)
    S-->>C: DHCPACK (confirm lease and options)
    Note over C: Apply IP, router, DNS configuration
~~~

- **DHCPDISCOVER:** a client lacking suitable configuration typically broadcasts within its broadcast domain to locate DHCP services.
- **DHCPOFFER:** one or more servers may propose an address and configuration; the client does not necessarily apply it immediately.
- **DHCPREQUEST:** the client selects a proposal or requests lease renewal, depending on DHCP state.
- **DHCPACK:** the server confirms lease parameters. In some cases, a server rejects with **DHCPNAK** or a client sends **DHCPDECLINE** when detecting an unsuitable address.

During initial allocation, the client may send from **0.0.0.0:68 to 255.255.255.255:67**. Responses may be broadcast or unicast depending on state, DHCP flags, and network topology. During **lease renewal**, the client typically contacts the issuing server via unicast at the appropriate stage; therefore not every renewal reproduces all four DORA messages.

> **Key point:** When multiple DHCP servers can respond in a VLAN, a client may receive **multiple OFFERs**. How a client selects an offer depends on its OS, state, and client policy; one cannot assume the server whose OFFER arrives first will always win.

### 1.2. Security-Critical DHCP Options

| DHCPv4 Field / Option | Function | Risk When Receiving Wrong Values |
| --- | --- | --- |
| **yiaddr** | IPv4 address proposed/assigned to client | Duplicate IP, out-of-subnet, unroutable |
| **Option 1 – Subnet Mask** | Defines direct on-link network scope | Wrong routing, loss of communication with same-VLAN hosts |
| **Option 3 – Router** | Default gateway for client | Loss of Internet or traffic sent to an unauthorized gateway |
| **Option 6 – Domain Name Server** | DNS resolver client will query | Spoofed resolution, query surveillance, redirection to fake endpoints |
| **Option 15 – Domain Name** | Domain name for host configuration | Internal name lookup failures or wrong search suffix depending on client |
| **Option 51 – IP Address Lease Time** | Address lease duration | Too short causes churn; too long prolongs bad configuration |
| **Option 54 – DHCP Server Identifier** | Server identifier per DHCPv4 rules | Helps identify chosen server, though not cryptographic proof of authenticity |
| **Option 58/59 – T1/T2** | Lease renewal and rebinding milestones | Influences when client seeks a server again |
| **Option 82 – Relay Agent Information** | Metadata added by supporting intermediate devices | Aids source/path identification where devices and policies allow |
| **Option 121 – Classless Static Route** | Supplies specific routes if client supports it | Can alter paths toward internal networks or sensitive services |

Not every client or OS applies every option. For example, a client may ignore unsupported options or prioritize another configuration mechanism. During an investigation, compare **options present in OFFER/ACK** with the **actual routes, DNS, and IP applied by the client**.

### 1.3. DHCP Relay and VLAN Boundaries

Initial DHCPDISCOVER broadcasts normally do not cross routers automatically. When a DHCP server serves multiple VLANs, a **DHCP relay agent** (on a router, L3 switch, or equivalent appliance) forwards requests to the configured server, typically setting the **giaddr** field to identify the receiving network.

~~~mermaid
flowchart LR
    C["Client in VLAN 20"] --> S["Access switch"]
    S --> R["DHCP relay / L3 gateway"]
    R -->|Forward request| D["Authorized DHCP server"]
    D -->|Reply via relay| R
    R --> S
    S --> C
~~~

An unauthorized DHCP server on the **same broadcast domain** can reply directly before the relay completes processing; configuring a central DHCP server properly is **insufficient** to stop another host from emitting OFFER/ACK on the access network. Conversely, a misconfigured relay can cause clients to receive leases from the wrong server even without a rogue device in the VLAN.

## 2. What Is a Rogue DHCP Server and Where Does It Come From?

**Rogue** refers to **unauthorized status**, not necessarily malicious intent. A home router accidentally plugged by its LAN port into a corporate switch with DHCP still enabled can cause disruption comparable to an intentionally spoofed device.

| Unexpected DHCP Source | Example | Common Impact |
| --- | --- | --- |
| **Personal router/AP** | Consumer router's LAN port plugged into corporate switch with default DHCP active | Clients receive wrong gateway/DNS or wrong IP range |
| **PC/VM sharing Internet** | Internet Connection Sharing enabled, lab software, or misbridged VM | OFFERs appear in enterprise VLAN |
| **IoT device or appliance** | Device with built-in DHCP server for private networks wired improperly | Causes allocation contention or conflicts |
| **Decommissioned/unapproved server** | Legacy DHCP left running after migration | Conflicting IP/option policies |
| **Misconfigured DHCP relay/helper** | Requests forwarded to a retired DHCP server as well | Issues unintended leases over a valid routed path |
| **Intentional behavior** | Endpoint sends OFFERs advertising attacker-controlled router or DNS | Breaks connectivity, alters paths, enables surveillance or follow-on attacks |

### 2.1. Attack Path Model

~~~mermaid
flowchart TD
    C["Client joining user VLAN"] --> Q["Sends DHCPDISCOVER"]
    Q --> A["Authorized DHCP server"]
    Q --> B["Rogue DHCP server within broadcast reach"]
    A --> OA["Valid OFFER"]
    B --> OB["OFFER with unapproved options"]
    OA --> X{"Which offer does client pick?"}
    OB --> X
    X -->|Selects valid| G["Policy-compliant IP/router/DNS"]
    X -->|Selects rogue| R["Applies unauthorized config or gets rejected"]
    R --> I["Outage, DNS/route hijacking, or data risk"]
~~~

Having a rogue server **does not guarantee** all clients receive bad configuration. Clients already holding valid leases, using static IPs, or not yet renewing may remain unaffected; OS behavior and renewal timing also create variation.

### 2.2. Possible Consequences

1. **Denial of service:** clients receive out-of-subnet addresses, nonexistent gateways, or broken routing configs; users lose network access despite active switch/Wi-Fi links.
2. **DNS redirection:** Option 6 points to an unapproved resolver; DNS answers may be manipulated or queries logged outside policy.
3. **Gateway redirection:** Option 3 points to an unfamiliar device. If that device actually forwards traffic and path conditions hold, eavesdropping/injection risk increases; otherwise the usual outcome is connectivity loss.
4. **Route manipulation:** certain DHCP options can alter routing tables on supporting clients, steering traffic onto unintended paths.
5. **IPAM drift:** leases on endpoints do not exist in the managed DHCP/IPAM database, hindering asset tracking and risking IP conflicts.
6. **Security control bypass/disruption:** DNS filtering, proxies, VPN split tunneling, network access control, or endpoint monitoring dependent on network configuration may stop working as designed.

**DHCP is not a service-authentication or application-encryption mechanism.** A rogue DHCP server can skew network settings, but intercepting HTTPS contents still depends on TLS validation, client trust stores, routing paths, and other conditions. Do not leap from "gateway changed" to "all traffic was decrypted."

## 3. Indicators of a Rogue DHCP Server on the Network

Several symptoms are easily mistaken for DNS failures, firewall blocks, Wi-Fi issues, or ordinary IP conflicts. Correlate data sources before concluding.

| Symptom | Possible Rogue DHCP? | Other Causes to Rule Out |
| --- | --- | --- |
| Hosts on same VLAN get **different gateways or DNS** outside policy | Yes, multiple option sources | VLAN/policy has multiple valid scopes, static IPs, VPN/MDM |
| Hosts get IPs **outside expected pool** or subnet | Yes | Wrong DHCP scope, wrong relay giaddr, self-assigned IP |
| Lose Internet after switching networks or renewing | Yes | Broken DNS, bad route, captive portal, overloaded primary DHCP server |
| DNS returns abnormal results for a group of clients | Possibly wrong Option 6 | Cache, split DNS, DNSSEC, proxy/VPN, faulty resolver |
| Logs show multiple DHCP OFFERs for one request | Possibly; compare server IDs | DHCP failover or multiple configured legitimate servers |
| Client falls back to **169.254.0.0/16** | Possible failure to obtain lease | Legitimate DHCP unresponsive, DHCP blocked, AP/switch fault |
| DHCP server shows valid lease but client uses different IP | Possibly | Stale lease, static IP, VM/container network, second DHCP source |
| Only one Wi-Fi floor or single switch affected | Possibly rogue plugged nearby | Wrong SSID–VLAN mapping, faulty DHCP relay, access port fault |

**169.254/16** is the IPv4 link-local range typically chosen by clients when no valid IPv4 configuration is obtained per OS capabilities. It **does not independently prove** a rogue DHCP server exists, nor should it be treated as a lease issued by a rogue server.

### 3.1. Three Critical Indicators in Packet Captures

When analyzing DHCPv4, focus on:

- **For the same transaction ID (xid) and client identity**, are there one or multiple DHCPOFFERs? Correlate by timestamp, client hardware address/`chaddr`, and protocol fields; any single field can be spoofed or duplicated.
- Do **Option 54** (server identifier), source IP, and Ethernet frame source MAC match the authorized DHCP inventory? In relayed traffic, these fields may point to different devices.
- Which **Option 3/6 and lease** in the final DHCPACK were actually applied by the client? A DHCPOFFER alone does not prove the client accepted that proposal.

DHCP messages can travel as broadcast or unicast; a packet's source IP is not always the best server identifier. Use **server identifier, giaddr, Option 82, interface/VLAN, and server-side logs** together.

## 4. Example Analysis of Two Competing DHCP OFFERs

Suppose VLAN 20 uses **10.40.20.0/24**. The authorized DHCP server is **10.40.20.5**, standard default gateway is **10.40.20.1**, and internal DNS is **10.40.0.53**. An unmanaged device at **10.40.20.250** also sends an OFFER.

| Field | OFFER from Authorized Server | OFFER from Unapproved Device |
| --- | --- | --- |
| DHCP message | DHCPOFFER | DHCPOFFER |
| Transaction ID | 0x5a12c031 | 0x5a12c031 |
| Client MAC | 02:11:22:33:44:55 | 02:11:22:33:44:55 |
| Option 54 – Server Identifier | 10.40.20.5 | 10.40.20.250 |
| Offered IP | 10.40.20.108/24 | 10.40.20.180/24 |
| Router (Option 3) | 10.40.20.1 | 10.40.20.254 |
| DNS (Option 6) | 10.40.0.53 | 10.40.20.253 |
| Lease time | 8 hours | 30 minutes |
| Inventory status | Approved | Unknown |

**Explanation:** The two OFFERs propose conflicting configurations for the same request, showing multiple configuration sources exist. However, **one cannot yet conclude the client used the unauthorized server**. Check DHCPREQUEST, DHCPACK, and the active IP/gateway/DNS configured on the client.

Example subsequent event sequence:

~~~text
10:04:11.002  DHCPDISCOVER  client=02:11:22:33:44:55  xid=0x5a12c031
10:04:11.019  DHCPOFFER     server_id=10.40.20.250  router=10.40.20.254
10:04:11.036  DHCPOFFER     server_id=10.40.20.5    router=10.40.20.1
10:04:11.070  DHCPREQUEST   requested=10.40.20.180 server_id=10.40.20.250
10:04:11.084  DHCPACK       server_id=10.40.20.250 router=10.40.20.254
10:04:11.120  Client        IP=10.40.20.180 gateway=10.40.20.254
~~~

This is a **synthetic log example**, not evidence from a live system. It shows the client selected the proposal from the unapproved server and received the corresponding ACK. To pinpoint the **originating device**, trace the **frame source MAC**, VLAN, switch port, AP association, or MAC forwarding table; do not assume the IP in Option 54 is unforgeable proof.

## 5. Locating Rogue DHCP and Preserving Evidence

### 5.1. Investigation Flow from Client to Physical Port

~~~mermaid
flowchart TD
    A["Client receives abnormal IP/gateway/DNS"] --> B["Save client config, timestamp, VLAN, lease"]
    B --> C["Capture DHCPDISCOVER/OFFER/REQUEST/ACK"]
    C --> D["Identify server_id, source MAC, giaddr, Option 82"]
    D --> E{"Is server on approved list?"}
    E -- "Yes" --> F["Check scope, failover, relay, and config changes"]
    E -- "No / Unknown" --> G["Check MAC table, port, AP/SSID, LLDP, and topology"]
    G --> H["Verify physical device and owner"]
    H --> I["Controlled containment, restore lease, verify, and retain evidence"]
    F --> I
~~~

### 5.2. Evidence Sources to Correlate

| Source | Useful Evidence | Limitations |
| --- | --- | --- |
| **Client** | IP/prefix, gateway, DNS, DHCP server identifier, lease acquired/expires, interface, and VLAN | Client may get different config after renewal; record timestamps |
| **Packet capture** | DISCOVER/OFFER/REQUEST/ACK, xid, option values, Ethernet source MAC, relay info | Only sees traffic at capture point; may miss packets or sit on wrong segment |
| **Switch DHCP snooping logs** | Violations of server messages on untrusted ports, VLAN, interface, MAC | Depends on feature enablement and vendor log/counter granularity |
| **MAC address table / LLDP** | Which switch port/uplink learned the MAC; neighbor devices | MACs can change/spoof; learning via trunk/AP does not always identify end host |
| **Wi-Fi controller/AP** | SSID–VLAN, client MAC, AP association, bridge path | Clients behind an AP do not necessarily appear on dedicated switch ports |
| **Authorized DHCP server** | Lease history, scope, reservations, failover partner | Absence of a lease on the authorized server does not prove client lacks config |
| **IPAM / CMDB** | List of approved servers, pools, VLANs, gateways, DNS, owners | Inventory may be stale |
| **Firewalls, DNS, proxies, endpoints** | Signs of clients querying non-standard resolvers/gateways, diverted flows | Downstream indicators do not replace DHCP packet evidence |

**MAC addresses and Option 54 can be spoofed.** For significant incidents, correlate multiple sources and verify the physical device on the actual network path; never blame a user solely from a network address.

### 5.3. Collection and Preservation

A case file should retain: timestamps with timezone, client MAC/IP, switch/AP/VLAN, server identifier, lease configuration, PCAP or event ID, DHCP snooping state, uplink/relay path, recent changes near onset, and device verification results. Scope PCAPs tightly; captures may contain MACs, hostnames, domains, and asset identifiers.

Store originals in an access-controlled repository, record collector and timestamp, compute SHA-256 hashes for PCAP files if appropriate, and analyze working copies. **A hash only proves the file was unaltered after hashing**, not that the capture covered the entire VLAN.

## 6. DHCP Snooping: Core Control at the Access Layer

**DHCP snooping** is a feature on supporting switches that separates **trusted** from **untrusted** ports for DHCP traffic. For DHCPv4, it can **block unauthorized DHCP server messages arriving on untrusted ports** while building a lease binding table for other controls. Exact behavior depends on vendor and configuration.

### 6.1. Trusted vs. Untrusted Ports

~~~mermaid
flowchart TD
    C["Client on access port\nUNTRUSTED"] --> S["Access switch with DHCP snooping on VLAN 20"]
    X["Rogue device on access port\nUNTRUSTED"] --> S
    S -->|Trusted uplink per topology| R["Authorized DHCP relay / Server"]
    R -->|Permitted DHCP OFFER/ACK| S
    S -->|Forward valid ACK| C
    S -. "Drop/alert rogue OFFER" .-> L["Switch logs / SOC"]
~~~

Deployment principles:

- **Enable DHCP snooping on the exact VLANs** serving clients and relevant DHCP traffic.
- **Endpoint access ports** are normally **untrusted**, since endpoints are not permitted to issue leases to other hosts.
- Mark as **trusted** only ports whose topology legitimately carries **authorized server/relay** DHCP server messages.
- Account for **trunks, uplinks, Wi-Fi APs, hypervisors, and relays**: a trunk carrying multiple VLANs should not automatically be trusted end-to-end without verifying devices and valid DHCP paths per VLAN.
- Review **Option 82, DHCP packet rate limiting, and binding table** policies against device capabilities. Misconfiguration can block legitimate DHCP.
- Maintain **monitoring** because port configuration changes or uplink swaps can silently break coverage.

A rogue device **behind an already-trusted port** may not be stopped by snooping on that access switch. Therefore restrict the trust domain, protect uplinks, and govern physical/hypervisor/Wi-Fi paths rather than treating DHCP snooping as absolute.

### 6.2. What Is the DHCP Snooping Binding Table Used For?

Switches can record **MAC – IP – VLAN – interface – lease time** for valid DHCP clients:

~~~text
VLAN  MAC                IP             Port       Lease remaining
20    02:11:22:33:44:55  10.40.20.108   Gi1/0/12  05:42:00
20    02:66:77:88:99:aa  10.40.20.109   Gi1/0/18  06:10:00
~~~

This is **illustrative data**. This table supports related controls:

| Control | Function | Caveats |
| --- | --- | --- |
| **Dynamic ARP Inspection (DAI)** | Validates ARP against bindings or suitable policy | Requires mechanisms for static-IP hosts; stale/wrong bindings cause false drops |
| **IP Source Guard** | Restricts source IP/MAC packets on access ports against bindings | Depends on traffic type, hardware, and policy; does not replace app auth |
| **DHCP snooping** | Blocks server messages on untrusted ports and learns bindings | Does not cryptographically verify server identity or stop Layer-3/7 attacks |

**DHCP snooping is not an all-purpose firewall.** It is especially effective at L2 boundaries where clients can hear DHCP broadcasts, while DNS security, segmentation, Wi-Fi authentication, VPN/ZTNA, IDS/IPS, and application controls are still needed per your threat model.

### 6.3. Option 82 and Relays: Helpful for Tracing, Requires Compatibility

**DHCP Option 82** can carry circuit ID or remote ID metadata inserted by intermediate devices. Some systems use it to distinguish access ports/paths and select scopes accurately. However:

- Never trust Option 82 sent arbitrarily by an endpoint unless controlled by infrastructure.
- Switches/relays may insert, replace, or strip Option 82 by policy; behavior differs across vendors.
- Servers and relays must agree on Option 82 handling; mismatches can prevent clients from getting leases.
- Identifiers in Option 82 normally trace only to a **network path/device**, not sufficient to authenticate a human user.

## 7. Additional Defense Layers

### 7.1. Physical and Device Access Controls

Practical measures include:

1. Disable or restrict unused switch ports; control port configuration changes.
2. Deploy **802.1X/NAC** and appropriate dynamic VLAN policies for managed devices.
3. Apply MAC/port security limits where appropriate to curb rogue devices plugged in, recognizing MACs can be spoofed.
4. Inventory APs, personal routers, IP phones, IoT, and hypervisors capable of running DHCP servers.
5. Separate **guest, user, IoT, management, and server VLANs** with clear trust boundaries.

An 802.1X-authenticated port **does not prove the endpoint is clean**: an authorized host can still accidentally enable a DHCP server service. Thus NAC and DHCP snooping complement each other.

### 7.2. Managing DHCP Servers, Scopes, and IPAM

Organizations should maintain a **source of truth** for:

| IPAM / CMDB Content | Example | Role |
| --- | --- | --- |
| VLAN and prefix | VLAN 20 / 10.40.20.0/24 | Defines the protected broadcast domain |
| Approved DHCP servers/relays | 10.40.20.5 / relay gateway | Baseline to distinguish rogue servers |
| Pools, exclusions, and reservations | 10.40.20.100–200 | Avoids duplicate IPs and governs allocation |
| Official gateway | 10.40.20.1 | Detects wrong Option 3 |
| Policy-compliant DNS resolvers | 10.40.0.53 | Detects wrong Option 6, aligns with DNS filtering |
| Lease time and DHCP options | 8-hour lease, route policy | Detects unexpected option or scope changes |
| Trusted switch ports and owners | Verified uplinks | Configures and audits DHCP snooping |
| DHCP failover/HA topology | Approved partner servers | Prevents mislabeling legitimate HA partners as rogue |

Monitor **DHCP server configurations**, changes to DNS/router options, firmware updates, and admin access controls. A rogue-like outage can originate from a **misconfigured authorized server**, so checking whether the server IP is on the approved list is not enough.

### 7.3. Active Monitoring and Response

Combine:

- **DHCP snooping violation logs/counters** on access switches.
- **Passive DHCP discovery** via port mirrors or IDS/NDR sensors per VLAN.
- **Comparing OFFER/ACK and Option 54** against inventory for unexpected IPs/MACs/`giaddr`.
- **Endpoint telemetry** tracking unexpected DHCP server, default gateway, or DNS changes.
- **DNS/firewall logs** detecting traffic toward unmanaged DNS resolvers or gateways.
- **Configuration-change alerts** on switches, Wi-Fi controllers, relays, and DHCP servers.

Monitoring must reduce noise: HA DHCP partners, valid relays, authorized lab VMs, or planned pool changes should not trigger attack alerts. Enrich alerts with **VLAN context, port, server ID, timestamp, scope**, and system owner.

## 8. Distinguishing DHCPv4, DHCPv6, and Rogue Router Advertisements

In **IPv6** networks, configuration mechanisms differ from IPv4:

- **DHCPv6** uses **UDP/546 on the client** and **UDP/547 on the server/relay**. It can assign addresses and configuration parameters depending on mode.
- **Router Advertisement (RA)** over ICMPv6 supplies router/default-gateway information and SLAAC/DHCPv6 signals. DHCPv6 **does not provide the default router in the style of DHCPv4 Option 3**.
- Clients can acquire IPv6 addresses via **SLAAC**, **stateful DHCPv6**, or a hybrid model depending on OS behavior and support.
- A **rogue RA** can advertise an incorrect router/prefix even when **no rogue DHCPv6 server exists**.

| Threat | Protocol / Message | Access Network Control |
| --- | --- | --- |
| Rogue DHCPv4 | DHCPOFFER/DHCPACK over UDP 67/68 | **DHCP snooping for IPv4** if switch supports |
| Rogue DHCPv6 | DHCPv6 Advertise/Reply and related messages over UDP 546/547 | **DHCPv6 Guard** or equivalent if supported |
| Rogue IPv6 router | ICMPv6 Router Advertisement | **RA Guard** and trusted-source device policy |
| IPv6 neighbor spoofing | ICMPv6 Neighbor Discovery | ND inspection/SAVI or equivalent depending on infrastructure |

**Do not treat DHCPv4 snooping as proof that IPv6 is protected.** Conversely, blindly blocking all ICMPv6 breaks Neighbor Discovery, legitimate Router Advertisements, and Path MTU Discovery. IPv6 policies must be designed separately and functionally tested.

## 9. Checking Client Configuration and Packet Captures

Run tools only on **devices or networks you are authorized to inspect**. Initial actions should mostly **read state**, avoiding mass renewals that overwrite old lease evidence or cause disruption.

### 9.1. Windows

~~~powershell
# View IPv4 address, DHCP Enabled, DHCP Server, gateway, DNS, lease time.
ipconfig /all

# View IP and gateway per interface.
Get-NetIPConfiguration

# View DNS resolvers per interface (IPv4).
Get-DnsClientServerAddress -AddressFamily IPv4
~~~

Record **interface name, MAC, DHCP server, Lease Obtained/Expires, IPv4, mask, gateway, DNS**, and collection timestamp. If the host has multiple adapters (Wi-Fi, Ethernet, VPN, VM), never assume the first adapter is the path experiencing the issue.

### 9.2. Linux

~~~bash
# IP config, routes, and default gateway.
ip -4 address show
ip -4 route show

# View IP and DHCP options if host uses NetworkManager.
nmcli device show

# View active resolvers if system uses systemd-resolved.
resolvectl status

# Observe up to 40 DHCPv4 packets on an authorized interface.
sudo tcpdump -ni eth0 -c 40 '(udp port 67 or udp port 68)'

# Observe up to 40 DHCPv6 packets if analyzing IPv6.
sudo tcpdump -ni eth0 -c 40 '(udp port 546 or udp port 547)'
~~~

Interface name **eth0** is illustrative only; many hosts use other names. On some networks, a client-side capture **may not see unicast OFFERs sent to other clients**. Observing the entire VLAN requires **SPAN/TAP** or an appropriately positioned, authorized sensor.

In **Wireshark**, useful display filters include:

~~~text
bootp
udp.port == 67 || udp.port == 68
bootp.option.dhcp == 2
bootp.option.dhcp == 5
dhcpv6
udp.port == 546 || udp.port == 547
icmpv6.type == 134
~~~

In many Wireshark versions, DHCPv4 still uses **bootp** field names. Verify field names for your installed version when filtering by options. **DHCP message type 2** is OFFER and **5** is ACK; **ICMPv6 type 134** is Router Advertisement.

### 9.3. What to Read in Packets

1. **Frame:** source/destination MAC, VLAN tag if visible, interface/sensor.
2. **IPv4/UDP:** source/destination, UDP/67–68; broadcast vs. unicast.
3. **DHCP:** transaction ID, `chaddr`/client ID, message type, Option 54, `yiaddr`, Options 1/3/6/51, and Option 82 if present.
4. **Timing:** which OFFER, REQUEST, and ACK correspond to the same client and transaction?
5. **Post-allocation verification:** did the client actually apply the corresponding IP/gateway/DNS?

Avoid capturing unrelated payload data. Captures can contain hostnames, MACs, and device metadata; enforce access controls and retention limits per organizational policy.

## 10. Risk-Based Response Workflow for Rogue DHCP

### Step 1 — Confirm Scope and Symptoms

Record time, building/floor, SSID, VLAN, switch, number of affected clients, and recent changes. Distinguish users offline from **receiving no lease** versus receiving an **incorrect lease**.

### Step 2 — Collect Evidence Before Changing Configuration

Save IP/gateway/DNS settings from a few representative clients, DHCP events, switch snooping logs, a brief capture in the right broadcast domain, and DHCP inventory. If multiple authorized servers/failover partners exist, check them before labeling a server rogue.

### Step 3 — Pinpoint the Server and Traffic Path

Use Option 54 and DHCPACK to identify the issuing server; correlate with source Ethernet MAC, **switch MAC table**, LLDP, AP association, or trunk-learned MACs. If the server sits behind a relay, inspect **`giaddr`** and helper configuration on the L3 gateway.

### Step 4 — Contain Impact Safely

Prioritize disabling or isolating the unauthorized DHCP source at the **confirmed port or device**, or apply tested DHCP snooping/ACL configurations. If the port serves multiple services, a voice VLAN, an AP, or a shared uplink, assess blast radius before shutting it down. Follow organizational change/incident-response procedures in production.

### Step 5 — Recover Clients

After blocking the rogue source, verify the authorized DHCP server can serve requests; renew leases or reconnect affected clients **in controlled batches**, confirming:

- IP/prefix belongs to the right pool.
- Default gateway matches policy.
- DNS resolvers and business options are accurate.
- Access to DNS, internal services, and Internet is restored.
- Logs confirm clients received DHCPACK from an approved server.

Never assume the whole network has recovered just because one client works again. Clients that have not renewed may retain bad leases until expiry or renewal.

### Step 6 — Post-Incident Security Review

If the rogue server supplied unauthorized DNS/gateways, evaluate the **risk that traffic traversed unapproved destinations** during the exposure window. Review resolver/proxy/endpoint logs and relevant authentication events; check whether sensitive data was accessed improperly. Do not conclude a breach occurred solely from a DHCPACK.

Finally, document gaps in topology, access switch configuration, DHCP snooping, NAC/IPAM, and device onboarding; select compensating controls per the threat model.

## 11. Case Study: Personal Router Breaks DNS and Gateway

### 11.1. Context

An office has VLAN 20, primary DHCP server **10.40.20.5**, gateway **10.40.20.1**, and internal DNS **10.40.0.53**. A group of employees begins losing application access when switching from Wi-Fi to Ethernet. Around the same time, support notes a personal router plugged into a switch port to share connectivity in a conference room.

The network team must not blame that router merely because of physical proximity.

### 11.2. Hypothetical Evidence

| Evidence | Observation | Reasonable Inference |
| --- | --- | --- |
| **E1 – client config** | Several hosts use gateway 10.40.20.254 and DNS 10.40.20.253 | Configuration mismatches baseline |
| **E2 – packet capture** | OFFER/ACK with Option 54 = 10.40.20.250, non-standard router/DNS | An unlisted DHCP server is issuing settings |
| **E3 – access switch** | DHCP source MAC maps to port Gi1/0/22 in VLAN 20 | Narrows down physical source for verification |
| **E4 – inventory** | Gi1/0/22 is not an authorized DHCP path; only approved DHCP server is 10.40.20.5 | Policy deviation confirmed |
| **E5 – physical check** | Personal router on Gi1/0/22 has DHCP server active | Direct evidence of device issuing rogue DHCP |
| **E6 – post containment** | No foreign OFFERs in capture; new clients get valid settings | Control effective within test scope |

### 11.3. Handling

1. Save affected clients' IP configs, DHCP events, and port/device records.
2. Confirm Gi1/0/22 serves only the rogue device before isolating the port per operational procedure.
3. Stop unauthorized OFFER emission into VLAN 20; then enable or fix DHCP snooping **matching verified topology** without blindly trusting all uplinks.
4. Perform controlled renewal on several affected clients and verify gateway, DNS, name resolution, routing, and applications.
5. Monitor long enough to catch remaining clients with stale leases or rogue servers reappearing on other ports.
6. Review personal router/AP policies, access port controls, device onboarding, guest Wi-Fi, and inventory.

**Residual risk:** An authorized endpoint can still launch a DHCP server on the access network if port controls are lacking, or a device behind a trusted uplink may evade snooping on the switch under review. Combine trust-zone reviews, inventory, and change monitoring.

## 12. Policy Design and Pre-Deployment Test Suite

### 12.1. Control Specification Template

~~~yaml
# Review model only, not directly deployable switch configuration.
control_id: NET-DHCP-004
objective: "Block unauthorized DHCPv4 server messages in user VLAN"
scope:
  vlans: [20]
  client_ports: "Access ports for user/guest endpoints"
  trusted_ports: "Only verified paths to approved DHCP server or relay"
approved_dhcp_servers:
  - "10.40.20.5"
allowed_network_parameters:
  prefix: "10.40.20.0/24"
  default_router: "10.40.20.1"
  dns_resolvers:
    - "10.40.0.53"
preventive_controls:
  - "DHCP snooping on VLAN 20"
  - "Access port trust review"
  - "802.1X/NAC as appropriate"
detective_controls:
  - "Snooping violation logs"
  - "DHCP offer server identifier inventory comparison"
owner: "Network Operations"
validation:
  - "Approved DHCP relay/server traffic is forwarded"
  - "Unauthorized DHCP server message on test untrusted port is blocked"
  - "Client obtains expected lease/options after policy change"
  - "Switch violation event can be correlated to interface/VLAN"
review_trigger: "New VLAN, AP, switch, relay or DHCP failover change"
~~~

Replace addresses, ports, VLANs, and criteria with actual topology details. If a switch lacks DHCP snooping support, evaluate alternative controls, exposure, and residual risk; a firewall between different VLANs does not necessarily see OFFERs exchanged between hosts on the same VLAN.

### 12.2. Authorized Test Matrix

| Test | Safe Verification Method | Expected Result |
| --- | --- | --- |
| **P1 – normal lease issuance** | Connect lab client to test VLAN; observe DORA via approved server | Receives right IP/router/DNS; server ID matches inventory |
| **P2 – lease renewal** | Let valid client renew in test environment | Not blocked by snooping or faulty relay |
| **P3 – relayed across VLAN** | Test client in relayed VLAN; inspect `giaddr` and server response | Relay/server works; OFFER/ACK reaches right VLAN |
| **N1 – unauthorized server** | In isolated, approved lab, send simulated DHCP server message from untrusted access port | Switch drops/logs per policy; no lease issued from this source |
| **N2 – wrong Option 3/6** | Analyze sample PCAP vs. baseline; never issue malicious leases on production | Alert or flag gateway/DNS mismatch |
| **N3 – wrong trusted port** | Review trust config and simulate paths in lab | No client access port trusted outside approved scope |
| **N4 – IPv6** | Test DHCPv6 Guard/RA Guard on dual-stack VLAN with authorized test traffic | Rogue DHCPv6/RA handled per policy while valid IPv6 keeps working |
| **O1 – telemetry** | Trigger a DHCP violation event in lab and trace logs | Shows timestamp, VLAN, interface, violation type, and owner |
| **R1 – recovery** | Remove rogue source in lab, then renew test client | Baseline config restored; DNS and apps function properly |

Never trigger **DHCP starvation** or broadcast competing OFFERs on a production VLAN to test policy; use an isolated lab, controlled packet replay/simulator, or built-in device diagnostics as appropriate. Before risky changes, prepare out-of-band management and rollback.

## 13. Monitoring and Operational Metrics

| Metric / Signal | Meaning | What to Verify |
| --- | --- | --- |
| Count of **DHCP server IDs** outside inventory per VLAN | Detects unexpected new allocation sources | Were valid failover/relay partners registered? |
| Count of **snooping violations** by switch/port/VLAN | Tracks server-message attempts on untrusted ports | Are false positives caused by wrong trust topology? |
| DHCP discover-to-ack latency | Allocation UX and relay/server performance | Is latency due to server, network, or policy? |
| DHCP lease success/failure rate | DHCP service health | Are static-IP clients or Wi-Fi faults separated? |
| Pool utilization and conflict rate | Detects IP exhaustion, bad reservations, or collisions | Do not conflate pool exhaustion with rogue DHCP |
| Rate of clients with non-baseline gateway/DNS | Signs of unauthorized configuration or scope changes | Check VLAN/role/VPN and approved exceptions |
| Changes to **trusted ports** and snooping config | Detects preventive-control drift | Is there a ticket/owner and post-change test? |
| Endpoints changing resolvers/gateways off-schedule | Detects user-impacting events | Is the client using VPN, Wi-Fi, or valid static config? |
| IPv6 Guard / RA Guard coverage | Ensures dual-stack networks are covered | Does not break legitimate RA/ND |

A high alert rate **does not automatically prove** dangerous rogue DHCP servers exist. It may stem from switch/VLAN changes, relay faults, or authorized test gear. SOC/network teams must **triage using topology and client state**, not raw event counts.

## 14. Common Misconceptions

1. **"Seeing two OFFERs definitely means an attack."** DHCP failover, multiple valid DHCP servers, or redundant configs can emit multiple OFFERs. Cross-check server inventory and policy.
2. **"The first Offer always wins."** How clients choose an offer is not an identical absolute rule across all operating systems.
3. **"A router firewall alone blocks rogue DHCP."** Clients and rogue servers in the same VLAN communicate at L2 without crossing the router.
4. **"Option 54 proves server identity."** Server identifier aids correlation, but is not cryptographically authenticated by default.
5. **"Enabling DHCP snooping is enough."** Trusted ports, VLAN coverage, relays, APs, hypervisors, DHCPv6, and monitoring must still be right.
6. **"All uplinks/trunks should be trusted."** Trust must follow approved server/relay paths; broad trust creates bypasses.
7. **"Seeing no rogue ACK means no problem."** Captures can miss packets or clients haven't renewed yet; inspect multiple vantage points.
8. **"A 169.254.x.x client got an IP from a rogue server."** That is typically IPv4 link-local fallback, not evidence of rogue DHCP.
9. **"Rogue DHCP and DHCP starvation are the same."** Rogue DHCP supplies unapproved config; starvation exhausts available addresses—they can co-occur, but are distinct issues.
10. **"DHCPv6 assigns the gateway like DHCPv4."** IPv6 default routers normally come from Router Advertisements, requiring separate RA controls.
11. **"A wrong gateway means HTTPS contents were exposed."** Evidence of actual path, TLS validation, involved systems, and impact is required.
12. **"Just blocking the rogue device immediately fixes all clients."** Existing leases may linger; verify and recover clients in batches.
13. **"MAC/OUI is sufficient evidence for attribution."** MACs can be spoofed or learned behind bridges/APs; confirm physical device and timestamped logs.
14. **"DHCP security replaces DNS protection."** Clients still need trusted DNS resolvers, DNSSEC/DoT/DoH where suitable, and application defenses.

## 15. Applied Exercises and Suggested Answers

### Exercise 1 — Reading DHCP OFFERs

A client in VLAN 20 receives two OFFERs with the **same xid and client MAC**. OFFER A has Option 54 **10.40.20.5**, Option 3 **10.40.20.1**. OFFER B has Option 54 **10.40.20.250**, Option 3 **10.40.20.254**. IPAM lists only **10.40.20.5** as an authorized DHCP server. What further information must be checked to determine whether the client was actually affected?

**Hint:** find DHCPREQUEST/ACK, the IP/gateway/DNS actually applied by the client, server identifier, and corresponding source MAC/port. OFFER B indicates a source to investigate, but does not by itself prove that lease was selected.

### Exercise 2 — Choosing Trusted Ports

A 24-port switch has ports 1–22 for workstations, port 23 connected to a guest Wi-Fi AP, and port 24 connected to an L3 gateway running DHCP relay. Identify **which location should be considered for trusting DHCP server messages** and explain why all access ports must not be trusted.

**Hint:** trust only the valid relay/server path per topology documentation and how the AP/SSID/VLAN operates; client access ports are generally untrusted. Verify traffic traversing the AP port rather than inferring trust solely from the device's physical label.

### Exercise 3 — Windows Loses Connectivity After Ethernet Plug-In

A Windows machine is using **169.254.1.20/16** with no IPv4 gateway. Support immediately concludes "rogue DHCP assigned the wrong IP." Is that conclusion well founded?

**Hint:** not yet. That is typically a link-local fallback when valid IPv4 cannot be acquired. Check L2 path, DHCPDISCOVER/OFFER, snooping policies, authorized server, relay, VLAN, and IP config before blaming a rogue server.

### Exercise 4 — Dual-Stack Network Still Switches Gateways

An organization enables DHCP snooping for IPv4. Several IPv6 clients still pick an unfamiliar default router. Which protocol and control should be investigated?

**Hint:** inspect **ICMPv6 Router Advertisements**, source MAC/port, network prefix, and **RA Guard** on the access network; evaluate DHCPv6 Guard separately. Do not look for DHCPv4 Option 3 to diagnose an IPv6 issue.

### Exercise 5 — Writing a Detection and Response Plan

A site has four VLANs (**USER**, **GUEST**, **IoT**, **MANAGEMENT**) and a central DHCP server reached via relay. Build a **threat→control→evidence** outline for rogue DHCP on USER and GUEST, addressing:

- How do authorized clients receive IP/gateway/DNS?
- Which ports are trusted per topology?
- What logs or packet evidence must be preserved when an unauthorized OFFER appears?
- How do you trace from Option 54 to the real device via MAC/switch/AP?
- When isolating a port that risks sharing an AP/uplink, how do you control disruption?
- When can clients be declared recovered, and what residual risks remain?

**Hint:** start by verifying broadcast-domain design, DHCP relays, DHCP snooping, and inventory, then validate each VLAN with authorized tests. Do not open trust everywhere or trigger mass renewals before preserving incident evidence.

## 16. Takeaways for Securing DHCP and IP Management

A **rogue DHCP server** is any **unauthorized** DHCP provisioning source under network policy, whether accidental or intentional. It can corrupt **IPs, routers, DNS, routes, and leases**, hurting availability and enabling further threats. To determine whether a client was truly impacted, correlate **DHCPOFFER → DHCPREQUEST → DHCPACK → client configuration**, rather than stopping at a single OFFER or alert.

Within **SECURITY_NETWORK_SECURITY**, practical protection relies on **DHCP snooping on the right access VLANs/ports**, paired with **NAC, segmentation, DHCP/IPAM inventory, relay controls, and traffic monitoring**. For IPv6 networks, evaluate **DHCPv6 Guard and RA Guard** independently. The investigation workflow uses packet captures, server identifiers, switch/AP logs, and lease data to pinpoint the misbehaving source, recover safely, and prevent recurrence while keeping legitimate connections running.
