# Monitoring unknown devices in wireless networks

**Monitoring unknown devices** is the process of observing, correlating identities, and classifying access points (**APs**) or endpoints (**stations/clients**) detected in a Wi-Fi environment to identify components that are **unauthorized, ownerless, or exhibiting risky behavior**. Observation covers more than devices already joined to the corporate WLAN: an impersonating AP, an unmanaged AP plugged into internal wired ports, clients repeatedly attempting auth, phones running hotspots, or IoT hardware on the wrong zone may all require triage.

This lesson belongs to the **Wireless security** chapter of the **SECURITY_NETWORK_SECURITY** module, connecting defense in depth across segmentation, firewalls, VPNs, IDS/IPS, and authentication through DNS protection, wireless security, and cloud infrastructure. The focus is analyzing RF signals and connection logs, threat modeling, intrusion monitoring, and secure network design. **Detecting an unknown device does not mean it is malicious**: a neighbor's Wi-Fi, permitted personal gear, or OS-randomized MACs regularly appear without indicating an incident.

**Safety principle:** conduct inventory, measurements, packet capture, and response strictly on infrastructure you manage or are authorized to test; never jam RF, inject disconnect frames, take over others' APs, or access out-of-scope hardware. Exercises use synthetic events and IDs without attacking live Wi-Fi networks.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **rogue AP**, **evil twin**, **neighbor AP**, **unauthorized client**, **unregistered BYOD**, **unknown IoT**, and authorized hotspots.
2. Understand what WIDS/WIPS sensors observe from **beacons, probes, associations, and RF telemetry**, along with monitoring limits.
3. Design telemetry flows across **WLAN controllers/APs, RF sensors, RADIUS/802.1X, NAC, switches, DHCP, DNS, firewalls, EDR, and SIEM** to identify devices and access scope.
4. Explain why **SSID, BSSID/MAC, RSSI, vendor OUI, or estimated location** cannot conclusively prove identity—especially under MAC randomization and multi-radio APs.
5. Build risk-driven alerting rules distinguishing **unrecognized devices** from **devices crossing trust boundaries**.
6. Design workflows for investigation, owner verification, safe remediation, and recovery without disrupting neighboring networks.
7. Validate detection effectiveness using synthetic datasets and a matrix covering **true positives, false positives, false negatives, and telemetry gaps**.
8. Manage inventory, log access privacy, sensor health alerts, and change control for enterprise WLANs.

## 2. What makes a Wi-Fi device “unknown”?

A device is **unknown** when systems cannot link it to trusted inventory/identity at observation time. A device is **unauthorized** when it lacks permission to use a given resource or function. **Suspicious** signals require investigation; **confirmed malicious** applies only when solid evidence supports it under incident-response procedures.

| Detection category | Description | Potential risk | Must verify |
| --- | --- | --- | --- |
| **Managed AP** | Org-managed AP with proper inventory and auth | Misconfiguration or abused admin account can still pose risk | Serial/controller ID, site, firmware, config, uplink port |
| **Rogue AP** | Unapproved active AP, especially if wired into protected internal networks | Opens WLAN entry bypassing NAC, policy, or segmentation | **Is it wired/bridged to real internal LAN?**, who owns it |
| **Evil twin / impersonating AP** | AP broadcasting names/traits to mimic a legitimate network | Steers clients onto wrong network; risks credential/traffic exposure depending on client defenses | SSID, security type, BSSID, server auth, client associations, multi-source sight |
| **Neighbor AP** | Nearby office/residential Wi-Fi inside reception range | Usually non-incident; may crowd channels or confuse users | Absent from internal wired LAN, external owner, venue policy |
| **Personal hotspot / tethering** | Phone/device creating an AP to share connectivity | May bypass corporate egress/DNS if corporate clients attach | Permitted by policy? Which network is the client actually using? |
| **Unauthorized client / station** | Client attempting or completing join onto unapproved WLAN | Wrong VLAN access, improper credentials, unmanaged device | RADIUS outcome, NAC posture, SSID, VLAN, session, identity |
| **Unregistered BYOD** | Personal hardware seen outside owner onboarding | Unclassified access; not inherently hostile | BYOD policy, guest onboarding, MDM/endpoint posture |
| **Uninventoried IoT/OT** | Newly spotted camera, printer, conference gear, sensor, industrial unit | Old firmware, weak passwords, lateral movement capability | Asset owner, device type, location, zone, required connections |
| **Temporarily authorized device** | AP/sensor/guest gear for events, testing, or contractors | Easily misflagged when change data is missing | Ticket, expiry, approved zone and connections |
| **Unidentified due to data gap** | MAC/SSID seen without association or controller logs | Misclassification caused by telemetry gap | Coverage, timestamps, observers, collector health |

**Matching a corporate SSID does not prove an evil twin**, since many venues share names like “Guest.” Conversely, an AP with an unrelated name plugged into an internal Ethernet jack can be a **far more severe wired rogue AP** than an external SSID spoofer off the wired LAN.

### 2.1. Three core classification questions

1. **Which device is it?** Can the observation link to inventory, credentials, radio/BSSID, serial, or an account?
2. **Where is it and what does it touch?** Only heard over the air, or linked to switch/VLAN/SSID, VPN, DNS, apps, and internal data?
3. **Is that behavior authorized?** A device permitted on Guest WLAN still has zero default permission to reach management or production.

Rather than stamping static “safe/dangerous” tags on MAC addresses, capture **identity + timestamp + network/zone + activity + evidence**.

## 3. Technical Wi-Fi signals used for detection

### 3.1. AP, SSID, BSSID, and radio

- **SSID:** user-visible Wi-Fi name; not proof of identity or ownership. Many APs share an SSID for roaming.
- **BSSID:** identifier of a basic service set in 802.11, typically shown as a MAC address per radio/virtual AP. **One physical device can emit many BSSIDs.**
- **Station/client MAC:** link-layer client address seen in exchanges; can be altered/randomized.
- **Radio/channel/band:** operational spectrum, such as 2.4 GHz, 5 GHz, or 6 GHz where supported.
- **AP name/controller ID/serial:** management metadata far more trustworthy than SSID/BSSID when sourced from controlled controllers/inventory.
- **RSSI/SNR:** signal strength/ratio at one receiver; aids coverage analysis yet cannot directly prove exact physical coordinates or distance.

Example of one valid controller-managed AP carrying two BSSIDs:

~~~text
Inventory device: AP-HN-F3-014
Controller ID:     wlc-prod-01
Serial:            LAB-AP-014
Site:              Floor-3
Corporate BSSID:   02:1A:2B:3C:40:10
Guest BSSID:       02:1A:2B:3C:40:11
Uplink port:       sw-f3-02 / Ethernet1/0/14
~~~

This is a lab record only. Never treat a BSSID from an RF scan as proof a unit holds that serial; check controller and switchports to **prove an AP belongs to enterprise infrastructure**.

### 3.2. Wi-Fi joining steps

~~~mermaid
sequenceDiagram
    participant C as Wi-Fi client
    participant A as Access Point
    participant W as WLC / NAC / RADIUS
    C->>A: Observe beacons / probes while scanning
    Note over C,A: SSID, BSSID, capabilities, channel observable
    C->>A: Authentication / Association (varies by WLAN type)
    A->>W: WLAN policy and Enterprise auth if configured
    W-->>A: Outcome and session / role / VLAN attributes
    A-->>C: Connection established or rejected
    Note over C,W: 4-way handshake / key setup per WLAN security
    C->>A: Protected traffic per session config
~~~

Simplified model. **WPA2/WPA3-Personal, WPA2/WPA3-Enterprise, and 802.11 variants** follow distinct detailed sequences; EAP/RADIUS does not appear on PSK/SAE networks. Do not mistake 802.11 link-layer “authentication” for application-level user identity verification. Some management frames appear **before data encryption is fully active**.

### 3.3. Data observable by WIDS

| Signal | Visible when sensor supports | Used for | Limitations |
| --- | --- | --- | --- |
| **Beacon** | SSID, BSSID, channel, advertised capabilities/security, timing | Spot new APs/SSIDs, broadcast config shifts | Can be spoofed; beacons do not prove wired LAN uplinks |
| **Probe request/response** | Client and AP discovery frames | Spot client/SSID scans, AP appearances | Probes may be suppressed/hidden; MAC randomization/privacy |
| **Association/reassociation** | Client attempting to join BSSID/AP | Identify active client and WLAN | Sensor must watch the right channel/time; controller logs are clearer |
| **Auth/EAP/RADIUS metadata** | Auth outcome, method, verified identity | Distinguish valid vs. failed auth and identity | Only from authorized systems; never log secrets/raw sensitive EAP |
| **Deauth/disassoc events** | Link teardown events | Analyze drops, roaming, anomalies | Not every event is an attack; some frames protected by PMF |
| **RSSI/SNR/channel utilization** | Power and spectrum load at receiver | RF zoning, channel conflict/congestion detection | Skewed by obstacles, multipath, power, antenna aim |
| **WLAN controller client session** | Serving AP, SSID, timestamp, role/VLAN, NAC outcome | Proof endpoint joined org WLAN | Blind to unmanaged external hotspots without RF sensors |
| **Switch MAC table / LLDP / port state** | Port-learned MACs and link state | Check if unknown AP links to wired LAN | Bridged MACs; LLDP can be missing or spoofed by external gear |

**Passive monitoring** listens to receivable frames without disrupting devices. Sensors need proper radios, channels, and dwell times; a sensor parked on one channel misses simultaneous traffic across the rest of the band.

### 3.4. Why can one device look like multiple devices?

Factors inflating “unknown device” counts without adding real people:

- One AP emits multiple BSSIDs on the same radio for Corporate/Guest/IoT SSIDs.
- Clients use **randomized MACs** while scanning, or per-SSID/time-rotating addresses by OS policy.
- Devices carry multiple interfaces (Wi-Fi, Ethernet, Bluetooth, cellular).
- Roaming clients bounce across APs, generating association logs across controllers.
- Multi-radio or multi-link devices (such as **Multi-Link Operation** in Wi-Fi 7 hardware) needing tailored identity models.
- Clients reset/recreate network profiles or swap adapters, changing MACs while the owner stays unchanged.
- Collectors receive duplicate events from retries or overlapping sensor views.

Thus, **counting observed MACs does not equal physical devices**; reports must separate **RF identities, authenticated sessions, and managed assets**.

## 4. Multi-layer architecture for monitoring unknown devices

~~~mermaid
flowchart LR
    RF["Wi-Fi space\nManaged APs, clients, neighbors, unknowns"] --> S["WIDS sensors / managed AP RF scans"]
    AP["WLAN controller / AP management"] --> COL["Collector / ingestion"]
    S --> COL
    SW["Switches, wired ports,\nDHCP, DNS, firewalls"] --> COL
    ID["802.1X / RADIUS / NAC,\nMDM / EDR inventory"] --> COL
    COL --> P["Parse, normalize,\ntime-align, deduplicate"]
    P --> E["Enrich:\nasset owner, site,\npolicy, session, RF"]
    E --> SIEM[("SIEM / WIDS analysis")]
    SIEM --> C["Case / SOC-NOC-WLAN triage"]
    C --> ACT["Approved response\nport control / NAC / device owner"]
    ACT -. "Update and verify" .-> AP
    ACT -. "Update and verify" .-> SW
~~~

Separate **RF observations** from **evidence of corporate network entry**. An unfamiliar SSID outside headquarters is purely an RF sighting; an uninventoried AP wired into a production Ethernet port is a physical access and LAN control issue.

### 4.1. Roles of WIDS and WIPS

A **Wireless IDS (WIDS)** observes and alerts on wireless events. A **Wireless IPS (WIPS)** adds active blocking/containment capabilities per product design, often tied into APs/controllers and WLAN policy. Feature names and scope vary across vendors.

| Component | Primary capability | Notes |
| --- | --- | --- |
| Passive RF sensor | Scans/analyzes AP and client signals on supported bands/channels | Physical placement, channels, and scan cadence dictate coverage |
| Managed AP in monitor mode | Captures RF telemetry alongside client service (per hardware) | Time-sliced radios can impact client capacity; plan carefully |
| WLAN controller | AP inventory, client associations, SSIDs, security profiles, roaming, logs | Cannot observe all external rogue APs across every channel alone |
| WIDS analytics | Compares BSSID/SSID/capabilities and behavior against policy | Must corroborate alerts with auxiliary sources |
| WIPS enforcement | Restricts/contains via WLAN/NAC or supported radio features | **Never blindly transmit deauth/jamming**; check authority, laws, impact |
| NAC/802.1X/RADIUS | Enforces identity, posture, and VLAN/role for managed clients | Cannot stop personal hotspots or external off-LAN APs |
| Wired access controls | Wired 802.1X, port security, switch governance | Vital for blocking rogue APs plugged into the LAN |
| SIEM/SOAR | Cross-source correlation, case tracking, response support | Never auto-isolate critical ports from one RF sighting alone |

**WIPS carries no automatic right to interfere with every AP broadcasting near the office.** Disconnecting third-party networks can violate policy/law and disrupt bystanders. Focus actions on **networks, accounts, ports, and APs owned by your organization**.

### 4.2. Network partitions and data paths

Typical WLAN partitioning:

- **Corporate WLAN:** 802.1X, verified identity/managed posture, approved role/VLAN; least-privilege service access.
- **Guest WLAN:** logically/routed isolated from management and data; dedicated egress policy.
- **IoT WLAN:** per-group permissions, microsegmentation/firewalls; tight east–west limits.
- **Management network:** dedicated to controllers/APs/sensors, admin APIs, and logs; unreachable from ordinary clients.
- **Quarantine/onboarding network:** for unverified devices, allowing enrollment/remediation only.

A rogue AP wired into the LAN can **bypass official WLAN admission policies** if wired switchports lack controls. Thus, unknown-device monitoring must link with **switchport authorization, NAC, VLANs, DHCP snooping, and firewalls**, not just RF listening.

### 4.3. Sensor placement strategy

| Location | Monitoring priorities | Common blind spots |
| --- | --- | --- |
| Crowded office floors | Corporate/Guest SSIDs, roaming, hotspots, BYOD | Interference, partitions, adjacent floors |
| Meeting / conference rooms | Unknown APs, casting gear, temporary hotspots | Many legitimate event-driven visitor devices |
| Manufacturing / OT areas | Industrial WLANs, IoT bridges, maintenance gear | Harsh RF; cannot risk disrupting safety gear |
| Warehouses and perimeters | Gate-adjacent APs, new hardware, guest bleed | Perimeter edge coverage and channel shifts |
| Data centers / IDF closets | LAN-plugged APs, unapproved wireless admin | RF NIDS cannot prove which switchport an AP uses |
| Branch offices | Synced inventory, per-site SSID policies | WAN/SIEM drops; local controllers drifting config |

**RF sensor coverage does not equal Wi-Fi client coverage.** Survey sensors by band, channel, power, obstructions, and capture goals; one sensor spot rarely covers an entire floor.

## 5. Data sources and device-identification evidence chains

### 5.1. RF observations vs. access logs

Suppose a sensor spots an unknown BSSID broadcasting **Corp-WiFi** near floor 3. From the beacon alone, we know **a signal claims** that name and capability set—**not** whether it connects to the corporate LAN, who owns it, whether clients joined, or what resources were touched.

If the controller logs Client X associating to a **managed AP**, RADIUS logs Identity X passing auth, NAC assigns Guest role, and the firewall permits Internet only, we see a **concrete connection session**. Conversely, an unknown AP might mimic the corporate SSID with **zero clients connected**, posing different exposure than one actively capturing client associations.

| Telemetry source | Key fields | Questions answered | Does not prove |
| --- | --- | --- | --- |
| WIDS RF | BSSID, SSID, channel/band, security caps, RSSI, first/last seen, sensor ID | Did a new AP/client signal appear? | Whether the AP connects to corporate LAN |
| WLAN controller | AP ID/serial, radio, BSSID, SSID, association, roam, session state | Which managed AP hosts the device? | Unmanaged off-controller hotspots without RF sensors |
| RADIUS / 802.1X | Auth result, verified identity, EAP method, AP/NAS, timestamp, session ID | Who/which device authenticated to WLAN? | That user owns every historical MAC seen |
| NAC / MDM / EDR | Device ID, certificate, posture, owner, device group, compliance | Is the client managed/authorized? | RF sensors still see agentless gear |
| DHCP | MAC/client ID, IP lease, VLAN, start/end timestamps | Which IP belonged to a client at a given time? | That the IP still belongs to that client later |
| Switch | Port/interface, learned MAC, VLAN, link state, dot1x status, LLDP if present | Is an AP/bridge wired into a specific port? | LLDP or MAC alone as verified identity |
| DNS / DHCP / gateway | Query metadata, protocol, source IP, next hop | Which network services did the device use? | Malicious intent or capability |
| Firewall / IDS / IPS | 5-tuple, action, policy, NAT mapping, sensor | Did the device touch sensitive zones? | App rights or compromise solely from IP |
| SIEM / inventory | Event correlation, asset owner, change tickets, approved SSID/AP | Does the device comply with policy? | That every inventory record is still fresh |

**Crucial point:** capture and store the **validity window** of identities/sessions. A DHCP IP or MAC in yesterday's log does not automatically belong to the same device or person today.

### 5.2. Trustworthy join keys and confidence levels

Classify identification confidence in tiers:

| Level | Data | Conditional confidence |
| --- | --- | --- |
| Preliminary observation | SSID, BSSID, RSSI, OUI, advertised name | **Low**: easily spoofed or changed; insufficient for ownership |
| WLAN session linkage | Controller ID, AP ID, association ID, role/VLAN, timestamp | **Medium to high** for managed-AP links if logs are authentic |
| Authenticated identity | 802.1X identity, EAP-TLS cert identity, NAC device ID, session record | **Higher** when cert validation, binding, and lifecycle hold |
| Endpoint/owner linkage | MDM asset ID, EDR host ID, CMDB owner, change ticket | **Valuable** when inventory is current, authoritative, and access-controlled |
| Actual network path | DHCP lease, switchport, flow logs, and firewall rule ID | **Confirms reachability** at observed points; does not prove motive |

Never promote an **inferred** attribution into **verified** inside SIEM. Set e.g. `identity_source=mac_oui_heuristic` and `confidence=low` when guessing hardware from an OUI rather than writing `owner=Employee-A` without proof.

### 5.3. MAC randomization and privacy

Modern OSs apply **MAC address randomization** during Wi-Fi scanning, per SSID, or on policy intervals. Addresses may stay stable per network for a window or rotate. Therefore:

- An uninventoried MAC does not automatically indicate an intruder.
- One device can emit multiple MACs over time; **never use MAC counts as exact headcounts**.
- **Vendor OUI** labels fail on locally administered addresses; never rely on OUIs to classify critical hardware types.
- Do not mandate disabling MAC randomization globally just to simplify tracking; weigh privacy and endpoint policy.
- On enterprise networks, use **802.1X certificate identities, NAC/MDM identities**, or verified credentials to bind sessions rather than treating MACs as sole identity.
- For unmanaged devices, collect only minimal security telemetry; govern retention and access.

Synthetic event example:

~~~text
09:00 - WLAN sees 02:11:22:33:44:55 on Corp-WiFi.
09:01 - RADIUS auth success; device certificate ID = lab-device-42.
14:00 - WLAN sees 02:66:77:88:99:AA after profile change.
14:01 - RADIUS auth success; device certificate ID = lab-device-42.

Interpretation:
  May be the same device across two sessions with different MACs,
  when certificate identity is properly validated and managed.
  Never merge arbitrary similar MACs or unverified certificate subject strings.
~~~

All MACs and certificate IDs above are **synthetic**. Certificates must undergo CA, trust-chain, identity-attribute, and validity validation via real NAC logic—never trust self-asserted subject strings.

### 5.4. NAT, proxies, and why IPs cannot attribute alone

A WLAN may send guests to the Internet via **shared NAT**. External cloud logs see only the egress IP, never the BSSID or client identity. Likewise, firewalls see only the **wireless gateway** IP if traffic is NATted or proxied:

~~~text
Client 10.40.30.55:53211 -> Gateway 10.40.30.1
NAT    203.0.113.20:41001 -> External service 192.0.2.80:443
~~~

Correlation requires **DHCP leases/roles, NAC sessions, time-aligned IP–MAC mappings, NAT source-port logs, and flow timestamps**. TEST-NET addresses here are illustrative, not production IPs. An external log holding a public NAT IP **cannot** identify the Wi-Fi user on its own.

### 5.5. Coverage quirks and RF localization limits

Some WLAN platforms combine signal readings across sensors to estimate AP/client zones. Accuracy depends on:

- Sensor placement/density and RF calibration surveys.
- Obstacles, multipath, transmit power, antenna patterns, and noise.
- Channel hopping, dwell times, and multi-band switches.
- Timing, client roaming, and building materials.

**Higher RSSI does not prove a device sits next to a sensor**; nor can uncalibrated RSSI readings pinpoint an apartment or exact person. Use localization strictly to **prioritize authorized physical checks** alongside switch/controller records—never treat predicted coordinates as identity proof.

## 6. High-priority detection cases

### 6.1. Unmanaged AP plugged into internal wired LAN

A personal AP gets plugged into a corporate switch. If the port lacks NAC or proper policy, Wi-Fi clients enter the LAN bypassing corporate WLAN controllers/802.1X.

**Verification flow:**

1. WIDS spots an uninventoried BSSID/SSID in an office zone.
2. Switch reports a newly active port, learned MACs, and AP/bridge-like traffic (initial indicator only).
3. Wired NAC/802.1X shows whether the port/device **is authorized** and which VLAN is assigned.
4. DHCP/firewall/flow logs reveal whether downstream devices pull IPs and reach networks.
5. Port owner, change tickets, and site owner confirm whether the device is approved.

**High priority** when evidence shows an unauthorized AP **bridged to sensitive internal zones** or bypassing controls. Proper action is **wired port control, narrowing VLANs/ACLs, or approved port shutdown**, rather than over-the-air deauth affecting bystanders.

### 6.2. Evil twin or SSID impersonation

Suppose the company broadcasts **Corp-Secure** with WPA2/WPA3-Enterprise and certificate-based RADIUS authentication. An unmanaged AP appears with the same SSID yet a differing security profile or unusual capabilities.

**Signals to check:**

- BSSID/PHY/security advertisements mismatch the managed AP list.
- SSID matches a protected network while cipher, AKM, or PMF diverges from policy.
- Are clients attempting to associate with the unapproved BSSID?
- Do RADIUS/controller logs show valid connections to managed APs?
- Do OS/client profiles **enforce EAP server certificate validation**, or were checks disabled?
- Are there demos, contractors, neighbors, or un-decommissioned old APs at that spot and time?

**Matching SSID/BSSID does not prove AP impersonation succeeded**: identical SSIDs arise coincidentally, and BSSIDs can be spoofed. Security differences heighten suspicion, yet still require identity/session data and authorized checks before concluding.

Key defenses are **MDM/GPO-enforced client profiles using EAP-TLS or approved Enterprise auth with strict server certificate checking**, disabling auto-join to untrusted networks, and WIDS monitoring/triage.

### 6.3. Unauthorized client attempting Corporate WLAN

An unknown client may attempt repeated associations or fail 802.1X auth. Benign causes like password rotations, expired certificates, or clock skew generate similar error bursts.

Separate states during triage:

| State | Proper interpretation | Evidence |
| --- | --- | --- |
| Probe/scan sees SSID | Client is discovering networks | RF observation; **unauthenticated** |
| 802.11 association attempt | Client tries linking | AP/controller event; may precede NAC |
| 802.1X failed | Rejected under current policy | RADIUS result/reason, AP ID, EAP method |
| 802.1X success, quarantined | Identity recognized yet posture/policy restricted | NAC role, cert/session, assigned VLAN |
| 802.1X success, corp role | Session admitted per policy | Verified identity, AP, VLAN/role, timestamp |
| Client subsequently enters sensitive zone | Real reachability requiring review | Firewall/flow/app logs and app authorization |

A client emitting many attempts **is not automatically brute-forcing**. Roaming, driver glitches, 802.1X patches, RADIUS timeouts, or stale profiles cause loops too. Evaluate **event rates per identity**, context, and scope of impacted gear.

### 6.4. Personal hotspots, BYOD, and unknown IoT

A phone hotspot can be legitimate backup connectivity, yet violates policy when:

- A corporate machine simultaneously bridges corporate/management WLAN with a hotspot, creating an unintended bypass.
- A user shares corporate-network access from a privileged laptop to unmanaged devices.
- A hotspot/bridge links the internal LAN to an unauthorized WLAN.

Distinguish **nearby hotspots** from **hotspots actively used by corporate hosts**, and **ticketed new IoT** from **ownerless hardware**. MDM/EDR or OS telemetry can show active interfaces, subject to endpoint access rights and privacy policy.

### 6.5. AP alters security profile or adds an SSID

A managed AP suddenly broadcasting a new SSID or dropping from Enterprise to weaker auth may be **config drift** or an approved edit. Inspect:

1. AP name/serial/controller and change history.
2. WLAN profile, AKM/cipher, PMF policy, VLAN/role.
3. Which profile the controller maps to that BSSID/SSID.
4. Which operator or automation modified settings, plus RBAC permissions.
5. Which clients connected while policy changed.
6. Whether paths opened from that SSID to sensitive networks.

**Never rely on beacons alone** to claim physical tampering; inspect actual controller configs and audit logs.

### 6.6. Anomalous management-frame events

Spikes in disassociation/deauthentication, association errors, or client ping-ponging can stem from RF noise, client drivers, channel shifts, AP reboots, 802.11r/PMF bugs, or active interference.

WIDS can spot suspicious patterns, yet **deauth counts alone cannot attribute an attack**. Compare:

- Radio metrics: airtime, noise, channel switches, DFS events, client counts.
- Controller/AP firmware, reboots, and change timelines.
- PMF negotiation/profiles and observed frame subtypes.
- Client behavior across APs/bands and corroboration from other sensors.
- Power, uplink, DHCP, or RADIUS outages driving reconnect loops.

Avoid **actively injecting frames** to “test WIPS” in shared environments without authorization, RF isolation, and impact assessment. In production, verify defenses safely via synthetic log injection and config audits.

## 7. Detection rules, prioritization, and false positives

### 7.1. Prioritize by impact, not alert title alone

| Sample case | Available data | Suggested priority | Must verify |
| --- | --- | --- | --- |
| Unknown BSSID broadcasts common name, no internal uplink | Neighbor RF beacon | **Low / Inventory** | Neighbor AP or legitimate event? |
| Corporate SSID broadcast by unmanaged AP, zero client joins | RF + managed AP inventory | **Medium / investigate** | Security profile, reach, client behavior, owner |
| Unapproved AP appears on production switchport | Switch/NAC + RF/inventory | **High** | Port, VLAN, owner, reachability, recent changes |
| Unknown client fails 802.1X a few times | RADIUS failed | **Contextual** | New device, expired cert, profile, or NAC glitch |
| Valid identity gets over-privileged admin role | NAC role + identity + firewall | **High** | Bad rule/config, app rights, actual access |
| Corporate SSID downgraded below baseline | Controller audit + RF | **High if active** | Change ticket, scope, impacted clients |
| Multiple APs lose WIDS heartbeats post-firmware | Sensor health | **Coverage gap** | Absence of data does not mean zero rogues |
| Personal hotspot active outside only | RF sight, zero corporate clients | **Low**, per policy | Never tamper with unowned external networks |
| Corporate client joins external hotspot, then anomalous flows appear | MDM/network telemetry + flows | **Investigate** | Actual connections, accessed data, device privileges |

Priorities are **illustrative**, not a mandatory scoring framework. Real priority depends on criticality, zone, network type, regulations, and verifiability.

### 7.2. Conceptual detection rule

~~~yaml
# Pseudo-YAML expressing intent; not directly runnable on WLC/WIDS/SIEM.
detection_id: WLAN-UNMANAGED-AP-01
title: Suspected unapproved AP with corporate wired connectivity
required_sources:
  - wireless_rf_observations
  - managed_ap_inventory
  - switch_port_or_nac_events
match:
  bssid_not_verified_as_managed: true
  observed_by_at_least_one_authorized_sensor: true
  wired_connection_evidence: required_before_label_rogue_connected
context:
  site: required
  event_time: required
  approved_change_or_exception: check
  critical_vlan: increase_priority_if_confirmed
action:
  create_case: true
  retain_raw_event_references: true
  isolate_wired_port: require_approval_and_dependency_review
  radio_disruption: disabled
~~~

The **`wired_connection_evidence`** condition enforces the principle: never label “LAN-connected rogue AP” solely from a corporate-looking beacon. Uplink proof comes from switchports and site verification; seeing matching MACs in two logs rarely proves physical equivalence without trusted mapping.

### 7.3. Tuning per site profile

A conference site sees nonstop new visitor hotspots, while a static warehouse expects an unchanging device roster. Rules need:

- **Baselines** for AP/client counts by hour, channel/band, site, and zone type.
- **Approved SSID/AP inventory** by serial, controller, site, and version.
- **Change calendars** for events, contractors, temporary APs, and firmware rollouts.
- **Grouping** multiple sensors seeing the same RF identity within a tuned window.
- **Deduplication** across retries/roaming while retaining `first_seen`/`last_seen` and observer count.
- **Confidence/uncertainty flags** for MAC randomization, RF localization, and unknown owners.
- **Negative tests** confirming unauthorized devices cannot enter Corporate/NAC roles.
- **Expiring exceptions**—never permanently allowlist an unverified new BSSID.

A naive rule like “**SSID == Corp-Secure and unlisted BSSID → auto-block**” generates severe false positives during AP replacements or when neighbors pick matching names. Better to open a case and check **inventory + security profile + wired link + client sessions + owner** prior to containment.

### 7.4. Separate confidence from impact

Compare two alerts:

~~~text
Alert A:
  RF sensor hears unknown SSID, strong RSSI.
  Confidence an AP is broadcasting: relatively high.
  Confidence the AP is wired to corporate LAN: insufficient.
  Confirmed impact: none yet.

Alert B:
  Switch/NAC logs an unapproved device linked on a port.
  DHCP/firewall logs production access from that VLAN.
  Confidence in network reachability: higher if logs correlate cleanly.
  Confirmed impact: verify actual privileges and actions.
~~~

Never add RSSI, beacon counts, event counts, and an opaque “AI threat score” into pseudo-proof without validation. **Model-predicted labels require evidence verification**, especially before disruptive response.

## 8. WLAN security configs supporting unknown-device monitoring

### 8.1. Authentication and encryption guard against unapproved devices

Monitoring cannot replace **admission control at connection time**. Match WLAN security to hardware support and organizational policy:

| WLAN / mechanism | Strengths and use cases | Operational/security notes |
| --- | --- | --- |
| **WPA2-Enterprise / WPA3-Enterprise with 802.1X** | Grants user/device permissions via auth infrastructure and RADIUS/NAC | Validate server cert/identity on clients; use approved EAP and ciphers |
| **EAP-TLS** | Authenticates via client cert and verified server identity; strong fleet governance | Needs PKI, cert lifecycle, revocation/policy, safe enrollment |
| **WPA3-Personal (SAE)** | Fits small sites or hardware lacking 802.1X | Use strong passphrases; shared secrets cannot attribute individual users |
| **WPA2-Personal (PSK)** | Needed for legacy compatibility | Rotate PSKs and isolate IoT; shared PSKs hinder attribution |
| **Enhanced Open/OWE** where supported | Encrypts open Wi-Fi links without shared passwords | **Does not authenticate AP/users like Enterprise**; does not replace TLS/authZ |
| **Open guest WLAN** if still used | Low-friction visitor access | Link data lacks Wi-Fi encryption; pair with captive portal/policy and app TLS |

Security characteristics of **6 GHz and modern Wi-Fi standards** differ from 2.4/5 GHz; adhere to band-specific security, PMF, and platform capabilities. Never assume APs broadcasting one SSID across 2.4/5/6 GHz share identical profiles or that sensors scan all three bands.

**Never use MAC filtering as primary authentication**: MACs can be spoofed/changed and do not solidly prove device identity. Authenticate via verified credentials or certificates and enforce least-privilege roles/networks.

### 8.2. PMF (Protected Management Frames)

**IEEE 802.11w / Protected Management Frames (PMF)** shields **certain key management frames** under negotiated session states, reducing spoofing of deauthentication/disassociation frames. However:

- PMF **does not prove a BSSID/SSID belongs to your organization**, nor stop others broadcasting lookalike names.
- Never assume **every beacon/probe/management frame carries PMF protection**.
- Distinguish PMF **capable, required, and negotiated** across WLAN and client capabilities; requiring PMF can lock out older clients.
- Correlate deauth alerts with PMF state, frame subtype, and controller logs rather than assuming attacks from alert names alone.
- Fast roaming and legacy firmware can interact with PMF; test compatibility prior to broad rollouts.

Monitoring should track both **expected and actual security policy** per SSID, including AKM/cipher, PMF, and approved exceptions.

### 8.3. 802.1X, RADIUS, and authorization flows

Typical Corporate WLAN control chain:

~~~mermaid
flowchart LR
    C["Enterprise client"] --> A["AP / WLC"]
    A --> R["RADIUS / AAA"]
    R --> I["PKI / IAM / device policy"]
    R --> NAC["NAC role / VLAN / posture"]
    NAC --> SEG["Network firewall / segmentation"]
    SEG --> APP["Apps with own AuthN/AuthZ"]
    A -. "Client/AP events" .-> LOG["SIEM / WIDS"]
    R -. "Auth result" .-> LOG
    NAC -. "Assigned role" .-> LOG
    SEG -. "Allow / deny logs" .-> LOG
~~~

Here, NAC may reside inside the controller, RADIUS engine, or an external appliance. Authentication can assign an approved role/VLAN, yet **does not grant universal access to every application inside that VLAN**.

Defensive controls:

1. Push client profiles via MDM or controlled management tooling.
2. Require **RADIUS server certificate validation pinning CA and expected identity**; block bypass options.
3. For EAP-TLS, protect private keys, govern cert issuance/revocation, and link identities to asset owners.
4. Limit counts and scope of non-802.1X IoT exceptions; never dump exception devices into production VLANs.
5. Log auth outcomes, assigned roles, timestamps, and AP IDs for triage—**never log passwords or secrets**.
6. Maintain RADIUS/NAC HA so auth-service outages aren't mistaken for malicious devices.

### 8.4. Network segmentation and wired controls

Even a tightly secured WLAN requires **firewalls/microsegmentation** by resource class:

~~~text
Corporate SSID -> identity/role policy -> approved APIs
Guest SSID     -> Internet egress per policy; DENY private management/data
IoT SSID       -> approved brokers/management; DENY east-west per design
Quarantine     -> onboarding/remediation endpoints; DENY production
AP management  -> controller/log servers; admin network only
~~~

To block unauthorized **wired AP plug-ins**, wired 802.1X, port security, trunk/tagged VLAN pruning, switch management ACLs, and port inventories prevent bypassing WLAN controls. Never hand out **production VLAN trunks** across arbitrary wall jacks.

### 8.5. Protecting the management plane

Treat **controllers, APs, RF sensors, RADIUS, NAC, and SIEM** as tier-zero security assets: enforce admin MFA/RBAC, authenticated TLS/APIs, firmware and certificate lifecycles, change audits, management VLANs, and tested backups. Compromising controller credentials lets attackers create officially “managed” rogue SSIDs or alter roles.

## 9. Collection, normalization, and correlation in SIEM

### 9.1. Monitoring pipeline

~~~mermaid
flowchart LR
    RF["WIDS RF observations"] --> COL["Collector / transport"]
    W["WLC, RADIUS, NAC, switches,\nDHCP, MDM, firewalls"] --> COL
    COL --> V["Validate schema, source, time"]
    V --> E["Enrich: site, asset,\nrole, session, approved changes"]
    E --> D["Dedup + entity resolution\nmark confidence"]
    D --> SIEM[("SIEM detections / case history")]
    SIEM --> TRIAGE["SOC + WLAN + Network owner"]
    V --> H["Sensor/collector health alerts"]
~~~

Heterogeneous sources use syslog, webhooks/APIs, JSON, queues, or cloud connectors. Prioritize **authenticated/encrypted transport**, buffering/retries, schema validation, timestamps, and idempotency. When collectors break, SIEM must raise a **visibility-loss alert**, never report “zero unknown devices.”

### 9.2. Recommended normalized event schema

| Logical field | Purpose | Interpretation warning |
| --- | --- | --- |
| event.id, event.time, ingest.time | Dedup and latency tracking | Separate event time from ingest time |
| observer.id, observer.site, observer.kind | Which sensor/controller/switch saw it | Cross-site sensors can hear neighboring APs over RF |
| event.category, event.action | Beacon seen, association, auth pass/fail, switch link, policy deny | Never map “observed” to “connected” |
| wlan.ssid, wlan.bssid, wlan.band/channel | RF identity | Can be spoofed or vary by radio |
| client.mac / client.session_id | Links client to session | MAC randomization and roaming change identifiers |
| ap.device_id / ap.serial / controller.id | Ties AP to managed inventory | Trust only from authoritative controller/inventory |
| auth.identity / cert_id / result | Captures 802.1X outcome | Validate identity; redact sensitive personal fields per policy |
| nac.role, vlan.id, switch.port | Evaluates LAN rights | Role/VLAN varies over time and policy |
| network.src_ip/dst_ip, ports, direction | Correlates DHCP/firewall/flows | Account for NAT, lease churn, and vantage point |
| rf.rssi, rf.sensor_count | Aids zone/radio insight | Never turn RSSI directly into exact coordinates |
| classification, confidence, rationale | Unknown/approved/suspicious/confirmed state | Preserve **rationale and source evidence**, not just a score |
| change.ticket, exception.expiry, owner | Explains temporary gear | Expired tickets do not authorize active gear |
| raw_event_ref, correlation_id | Decision audit trail | Retain raw logs under proper retention and access control |

### 9.3. Synthetic JSON events

~~~json
{
  "event_id": "wids-hn-f3-0001",
  "event_time": "2026-11-28T03:00:00Z",
  "ingest_time": "2026-11-28T03:00:02Z",
  "observer": {"id": "rf-sensor-f3-02", "site": "HN-F3", "type": "passive_wids"},
  "event": {"type": "ap_beacon_observed", "action": "observed"},
  "wireless": {
    "ssid": "Corp-Secure",
    "bssid": "02:7A:30:40:50:66",
    "band": "5GHz",
    "channel": 36,
    "security_advertised": "lab-security-profile-differs-from-baseline"
  },
  "radio": {"rssi_dbm": -60},
  "inventory": {"managed_ap_match": false},
  "classification": "unverified_rf_ap",
  "confidence": "medium",
  "connected_to_corporate_lan": "not_established"
}
~~~

This is an **illustrative schema**, not a specific WLC/WIDS vendor format; site, BSSID, and times are synthetic. **This event does not say the AP breached the LAN.** When subsequent controller/wired logs arrive, SIEM should append new evidence and evolve classification over time.

Corroborating switch event example:

~~~json
{
  "event_id": "switch-hn-f3-0042",
  "event_time": "2026-11-28T03:00:10Z",
  "source": "managed_switch",
  "switch": {"id": "sw-f3-02", "port": "1/0/22", "vlan": 120},
  "observation": {
    "link_state": "up",
    "learned_mac": "02:7A:30:40:50:66",
    "device_authorization": "unapproved",
    "owner_record": null
  },
  "classification": "unapproved_wired_attachment_requires_verification",
  "notes": "MAC match is a lead; confirm physical/link identity before containment"
}
~~~

In reality, **an AP's BSSID does not necessarily equal its Ethernet uplink MAC**. Matching MACs across two logs can reflect hardware behavior or spoofing; verify mapping via controller, checked switch LLDP, NAC, or site inspection before concluding they are the same physical box.

### 9.4. Tiered correlation rules

**Use case A – Unrecognized AP near Corp-Secure:**

~~~text
IF RF sensor sees SSID in Corporate list
AND BSSID unverified as managed
AND security advertisement differs from WLAN baseline
THEN open case "SSID impersonation suspected"
     attach sensor/site/first_seen/last_seen
     query managed AP inventory and client association evidence
     DO NOT label "rogue wired AP" or transmit disconnect frames
~~~

**Use case B – Unknown AP possibly wired into LAN:**

~~~text
IF RF alert flags unapproved AP
AND switch/NAC shows unapproved attachment evidence
AND physical device/port mapping is verified
THEN elevate priority by VLAN/role and reachable assets
     assign case to network owner and onsite support
     contain solely on org-owned port/policy with approval
~~~

**Use case C – Unknown client receives overly broad role:**

~~~text
IF RADIUS auth result == success
AND NAC identity/device posture fails requirements
AND assigned role grants out-of-policy production reachability
THEN open NAC / WLAN authorization audit case
     check VLAN, policy edits, firewall flows, and asset owner
     restrict privilege per workflow; do not assume confirmed breach
~~~

**Use case D – Coverage degradation:**

~~~text
IF sensor heartbeat / RF scan coverage stops reporting
OR WLAN controller log export fails
THEN alert "wireless monitoring blind spot"
     record site, sensor, time window, estimated data loss
     never conclude "no rogue APs present" during the outage
~~~

These rules express **detection logic**, not copy-paste syntax for any particular SIEM. Build appropriate schema mappings, event-time windows, and access controls.

### 9.5. Avoiding false correlation during client roaming

A client can leave a floor-2 AP and attach to a floor-3 AP within seconds. If SIEM turns every “new BSSID + reassociation” into an unknown-device case, alert fatigue explodes. Instead:

- Separate **AP BSSID** from **client MAC** and verified identities.
- Record old/new AP IDs, timestamps, roam reasons, and session continuity where supported.
- Join via **session ID, cert/device ID, controller records**, and calibrated time windows.
- Never merge distinct users merely because they share a NAT/gateway IP.
- When multiple sensors report the same frame/event, deduplicate by sensor/event ID while retaining sensor counts for coverage visibility.

### 9.6. Sensor health is a security alert

Watch for silent APs/sensors, packet drops, disabled channel scanning, CPU saturation, collector queues, parser failures, ingest lag, and clock skew. **Silence alerts** must be engineered proactively: if a floor loses telemetry, WIDS loses visibility into new hardware.

## 10. SOC/NOC triage workflow for unknown devices

### 10.1. Investigation steps

1. **Intake alert and classify event type:** RF observation, auth failure, client association, wired port, or policy breach.
2. **Check telemetry health:** is the sensor healthy, clock synced, and event non-duplicate?
3. **Cross-check inventory/approved changes:** SSID/BSSID/serial/owner/ticket/site and temporary AP expirations.
4. **Verify radio/site context:** which sensors saw it, what band/channel, could it be a multi-BSSID managed AP or known neighbor?
5. **Verify real connectivity:** controller sessions, RADIUS/NAC, switchports, DHCP/IP mappings, firewall/flows, and authoritative logs.
6. **Assess risk:** did it enter corporate LAN/sensitive roles or degrade service?
7. **Pick scoped response:** adjust policy, lock credentials, NAC quarantine, restrict switchport, contact asset owner, or run approved physical check.
8. **Verify post-action:** forbidden path closed as expected, legitimate devices keep working, alert and action outcomes logged.
9. **Close and improve:** update inventory, exceptions, WIDS rules, MDM profiles, NAC policies, training, or change processes.

### 10.2. Decision flowchart

~~~mermaid
flowchart TD
    A["WIDS/SIEM: unknown device"] --> B{"Sensor and event valid?"}
    B -- "No / incomplete" --> BH["Restore telemetry,\nmark unknown"]
    B -- "Yes" --> C{"In inventory / change ticket?"}
    C -- "Yes" --> CI["Verify serial, site,\npolicy, and validity"]
    C -- "No" --> D{"RF sighting only or real connection?"}
    D -- "RF only" --> RF["Evaluate neighbor / hotspot /\nSSID impersonation, monitor"]
    D -- "Network evidence exists" --> E{"Crossed privilege / sensitive zone?"}
    E -- "No" --> P["Onboard/register, bound role,\nconfirm owner"]
    E -- "Yes or severe" --> F["SOC/NOC review & approve\nscoped containment"]
    F --> G["NAC / wired port / ACL\nor lawful management action"]
    G --> H["Verify, preserve evidence,\nrollback if needed"]
    CI --> H
    RF --> H
    P --> H
    BH --> H
~~~

### 10.3. Response actions and their impacts

| Action | Usually appropriate when | Conditions/limits |
| --- | --- | --- |
| Open ticket, monitor closer, onsite inventory | RF observation only, low/unverified risk | Never assume the gear belongs to your organization |
| Confirm with site manager/owner | Unticketed AP/IoT spotted in meeting room/warehouse | Collect no user data beyond operational need |
| Place managed client into quarantine role | Identity/session on org WLAN fails posture | Requires owner, workflow, onboarding path, and rollback |
| Shut/restrict org switchport | Confirmed unauthorized wired AP attachment | Verify port isn't trunking critical services/users; obtain approval |
| Revoke abused credentials/certificates | Evidence shows stolen/misused identity or rights | Check scope, incident procedures, and recovery impact |
| Update WLAN profile / raise PMF/802.1X bar | Security baseline falls short | Test client/IoT/legacy compatibility and cutover plan |
| Warn users off suspicious SSIDs | Active impersonation warrants user caution | State official network names/configs; avoid accusing neighbors prematurely |
| Strengthen NAC/port controls | Wired rogue AP traced to open LAN jacks | Prevent unauthorized access on owned switches |
| Active RF countermeasures | Some WIPS offer radio interference features | **Never default**; requires authority, legal, impact, and formal process review |

**Never automatically use deauthentication against a suspect AP.** RF interference disrupts third-party hardware, threatens operational safety, and can breach local regulations. Managing **your own switches, NAC, firewalls, and identities** is far more controllable and auditable.

### 10.4. Example case: unknown AP near a utility room

A sensor detects an uninventoried BSSID broadcasting **Corp-Secure**. Switch logs in the same wing show an unapproved Ethernet port up, yet do not confirm which device sits on that port.

**Do not jump straight to assuming both events are the same box.** SOC/NOC must verify port–asset mapping with management data and authorized onsite checks. If an unmanaged AP is confirmed wired to a **production VLAN**, prioritize securing that switchport, audit recent sessions/flows, rotate exposed credentials, and inspect switch configs. If it turns out to be a neighbor's lookalike SSID, document it and tune rules to cut noise.

### 10.5. Auditable case template

| Field | Details to record |
| --- | --- |
| Case ID and timestamps | ID, first_seen, last_seen, event_time, and timezone |
| Observation type | AP beacon, association, auth, wired port, policy change, health gap |
| Source/observer | Sensor/controller/switch ID, site, data reliability |
| Wireless identity | SSID, BSSID, band/channel, security profile, MAC if needed |
| Asset comparison | Serial/controller/AP ID, owner, change ticket, inventory match |
| Session/network evidence | RADIUS outcome, NAC role, switch VLAN/port, DHCP lease, firewall flows |
| Risk and bounds | Known/unknown/unauthorized/confirmed, observed impact, missing data |
| Response | Approver, action, timestamp, scope, and rollback |
| Verification | Did it block the path? Are valid clients healthy? Did alerts drop? |
| Follow-up | Owner, review date, inventory/policy updates, and evidence |

## 11. Threat modeling in unknown-device monitoring

WIDS/WIPS design should start from **assets to protect, paths, and trust boundaries**, not just attack signature lists. A device transmitting over the air has very different privileges and blast radius than one holding an active LAN role.

### 11.1. Threat scenario matrix

| ID | Asset/boundary | Risk scenario | Preconditions | Controls and evidence |
| --- | --- | --- | --- | --- |
| W-01 | Corporate Wi-Fi | Unapproved AP broadcasts matching SSID | Users can confuse APs and associate | Enterprise client profiles, server cert checks, WIDS RF + association telemetry |
| W-02 | Production LAN | Rogue AP plugged into unprotected switch | Port grants internal LAN access to unapproved gear | Wired 802.1X, port controls, DHCP/flows, switch evidence |
| W-03 | Guest → production | Guest client reaches sensitive VLANs/zones | Over-permissive firewall/ACL/role | Default-deny segmentation, negative reachability tests |
| W-04 | WLAN identities | Credentials/certificates abused | Identity authenticates wrong person/device | PKI lifecycle, NAC/AAA audits, endpoint investigation |
| W-05 | IoT fleet | Unmanaged IoT lands on broad network | Shared PSK or wide exception VLAN | IoT inventory, NAC/roles, network isolation, app authZ |
| W-06 | Control plane | Controller/WIDS account tampered | Over-broad admin rights, weak audit | MFA, RBAC, config diffs, SIEM alerts |
| W-07 | Wireless availability | Mass client drops | RF interference, misconfiguration, or disruption | PMF per design, RF metrics, controller/session logs |
| W-08 | Monitoring coverage | Sensors down or blind to new bands | Visibility gap exists | Heartbeats, surveys, channel/band coverage audits |
| W-09 | Privacy | Probe/identity logs over-collected or leaked | Uncontrolled queries/exports | Data minimization, retention, RBAC, export audits |
| W-10 | Identification | MAC randomization skews owner attribution | SIEM joins by MAC/OUI ignoring time/session | EAP-TLS/MDM identity, confidence tags, event-time joins |
| W-11 | Response automation | SIEM auto-shuts critical port on bad RF alert | Lacks human review/scope/rollback | Approvals, dependency checks, dry runs, time-bound changes |
| W-12 | Hybrid/campus links | Branch AP logs arrive late; SIEM mis-groups | WAN lag, clock skew, collector retries | Event time, buffering, dedup, and data-quality flags |

### 11.2. STRIDE for wireless networks

- **Spoofing:** AP mimics corporate SSID/BSSID, or device uses invalid identity/credentials.
- **Tampering:** WLAN security profile, VLAN/NAC role, or controller config altered without authorization.
- **Repudiation:** inability to trace who joined Corporate WLAN because only randomized MACs exist without RADIUS/session logs.
- **Information disclosure:** client joins wrong AP; logs expose personal device/identity details or cleartext traffic.
- **Denial of Service:** AP/controller or RF overloaded/disrupted; aggressive WIPS countermeasures themselves cause outages.
- **Elevation of privilege:** Guest/IoT or unlisted gear receives a production role via bad policy or abused admin access.

STRIDE clarifies **which attack paths need added prerequisites**. For instance, a lookalike SSID creates only an association trap; stealing credentials or reading data still depends on EAP server validation, encryption, user actions, apps, and adjacent controls.

### 11.3. Defensive attack tree

~~~mermaid
flowchart TD
    A["Risk goal: unauthorized device\naccesses or disrupts WLAN"] --> B{"Access vector"}
    B --> C["Via RF/SSID"]
    B --> D["Via LAN/uplink"]
    B --> E["Via abused valid identity"]
    C --> CF["WIDS, client profiles,\nserver certificate validation"]
    D --> DF["Wired NAC, switch/port controls,\nsegmentation, change audits"]
    E --> EF["PKI/AAA, posture,\nroles and authorization"]
    CF --> R["SIEM triage and evidence"]
    DF --> R
    EF --> R
    R --> S["Containment on owned infra\nand approved rollback"]
~~~

This diagram highlights **defensive choke points**, not instructions to build fake APs or exploit external networks.

### 11.4. Residual risk and application authorization

Even when guests/IoT land in the right VLAN on managed APs, firmware bugs, default services, leaked accounts, or weak app authorization still create risk. Therefore:

1. Enforce **least privilege** in network policy and monitor east–west traffic.
2. Require application/service authentication and authorization—never trust “connected to Corporate SSID” alone.
3. Patch APs, controllers, clients, and IoT firmware.
4. Feed firewall/IDS/IPS/DNS/EDR logs into SIEM to spot post-join behavior.
5. Keep AP management and AAA infrastructure in an isolated management zone.

## 12. Controlled monitoring deployment

### 12.1. Step 1 — Define scope and inventory

Before turning on alerts:

- Inventory **sites, floors, zones, authorized SSIDs, BSSIDs/radios, AP serials/controllers, switch uplinks, and owners**.
- List **bands/channels** requiring visibility, including 6 GHz if deployed and supported by sensors.
- Classify **Corporate, Guest, IoT, Quarantine, and Management** networks.
- Document expected nearby networks: co-tenants, contractor events, or visitor venues.
- Specify expected WPA/802.1X/PMF standards, CA/certificates, roles, VLANs, and NAC policies.
- Assign inventory governance and onboarding/offboarding flows for APs, IoT, BYOD, and event gear.
- Establish approved **privacy, retention, and investigation access** policies.

Never build inventory solely from a single RF scan; source from trusted management systems and reconcile periodically.

### 12.2. Step 2 — Survey sensor coverage

Assess by zone:

| Question | How to verify |
| --- | --- |
| Which bands/channels do sensors scan? | Radio configs and RF survey results from authorized tools |
| Can sensors spot new APs on protected floors/areas? | Place an authorized test device or emit synthetic test events; never scan outsiders |
| Do sensors see all BSSIDs of managed APs? | Compare RF observations against controller inventory |
| Do sensors lose coverage while serving clients? | Monitor radio modes, scan schedules, channel utilization |
| Are there blind spots on DFS/channel shifts or 6 GHz? | Test monitoring capabilities per hardware and local regulations |
| Do WAN/collector disconnects raise alerts? | Heartbeat tests, queue depth, and delivery alerts |
| Do any sensors pick up signals outside org premises? | Review privacy policies and data-handling boundaries |

**Never test using deauthentication or jamming against neighboring networks.** Use an authorized lab AP broadcasting a test SSID or replay synthetic observations in SIEM to verify detection rules create the right cases.

### 12.3. Step 3 — Build reliable ingestion pipelines

Connect controllers, sensors, NAC/RADIUS, switches, DHCP, and firewalls via supported log exports. Verify:

1. **Time synchronization** (UTC in SIEM and NTP on gear).
2. **Verifiable sources**: collectors confirm which AP/controller sent logs, rejecting forged external input.
3. **Secure transport**: authenticated and encrypted where supported; least-privilege ingest credentials.
4. **Buffering/retries/dedup**: no silent log loss across WAN drops; no duplicate events after retries.
5. **Schema mapping**: distinguish seen, associated, authenticated, authorized, denied, disconnected, and contained.
6. **Data quality**: without switch evidence, wired-rogue status must remain **unverified**.

### 12.4. Step 4 — Detection-only first, enforcement second

Start in **alert-only/counting** mode to establish baselines and tune false positives. Existing access controls (like NAC keeping unidentified clients off production VLANs) can stay active—never lower existing defenses just because WIDS is tuning.

Once rule evidence stabilizes:

- Add verified valid SSIDs/BSSIDs to inventory; **never** auto-trust an SSID just because it appears often.
- Separate “unknown RF AP” rules from “unapproved wired AP” and “unauthorized Corporate association.”
- Tune per site, band, role, and maintenance schedule; assign owners.
- Build test cases for valid new APs, neighbor hotspots, randomized client MACs, auth failures, confirmed wired rogues, and sensor log loss.
- Establish approval workflows for wired-port containment, NAC/quarantine, or WLAN profile changes.

### 12.5. Step 5 — Pre- and post-change validation

| Test | Expected result |
| --- | --- |
| Add managed AP with ticket, serial, and standard config | Inventory syncs; not flagged rogue post-sync |
| Unapproved test AP appears in RF, no LAN uplink | Observation or suspicion alert; **no** wired-access claim |
| Unapproved gear plugged into wired port | Wired NAC blocks/restricts per policy and logs |
| Client with valid cert and right profile | Corporate WLAN auth succeeds with matching role |
| Client missing cert or wrong server check | Blocked from production role |
| Guest client probes management zone | Firewall/segmentation denies cleanly |
| Approved IoT device | Reaches permitted broker/service only, blocked from production |
| Client MAC changes per OS | Does not duplicate cases or misassign owner when verified identity proves continuity |
| WIDS sensor or collector stops heartbeats | SIEM alerts coverage loss; never claims zero unknown APs |
| Quarantine recovery test | Role/port restores cleanly per approval without collateral outage |

### 12.6. Step 6 — Lifecycle governance

Whenever swapping controllers, AP firmware, SSIDs, security profiles, EAP/CA, enabling 6 GHz, changing switches/uplinks, deploying MDM, opening branches, or altering SIEM schemas, **review detections and coverage**. Rules that worked cleanly can break when new hardware shifts BSSIDs or RADIUS changes log formats.

Document **change versions**, owners, review dates, health thresholds, and regression tests in runbooks. Event/contractor exceptions need explicit expirations; revoke permissions afterward and confirm temporary devices are gone.

## 13. Metrics, troubleshooting, and detection quality

### 13.1. Metrics to track

| Metric | Interpretation | Notes |
| --- | --- | --- |
| Managed AP inventory coverage | Percentage of cataloged APs actively monitored and mapped to sites | Do not count raw BSSIDs alone |
| RF sensor coverage by band/channel | Areas/channels with verified visibility | Account for blind spots or insufficient dwell time |
| New/unknown RF identities per site | Trend of APs/clients missing inventory match | Does not equal physical headcount or attack count |
| Auth success/failure by SSID/identity | Connection health and NAC behavior | Failures can stem from expired certs, drivers, or RADIUS |
| Confirmed rogue wired attachments | Cases with solid out-of-policy uplink evidence | Requires clear verification standard |
| Investigated false-positive rate | Detection quality and SOC load | Never treat “closed case” automatically as false positive |
| Time to detect/triage/contain | Process speed by severity | Never chase speed via uncontrolled auto-blocking |
| Sensor/collector heartbeats and lag | Telemetry trustworthiness | Dropped logs must fire health alerts |
| NAC role drift / policy violations | Devices granted out-of-design rights | Cross-check change calendars and IAM |
| User experience | Roam failures, drops, auth latency | Monitor impact of rule/PMF/firmware updates |
| Quarantine impact / rollback success | Ability to restore valid access | High quarantine counts are not a trophy |
| Log retention/access audits | Privacy and data governance | Minimize unneeded MAC/identity/sensitive storage |

### 13.2. Common false-alarm causes

| Symptom | Common cause | Action |
| --- | --- | --- |
| Many “unknown” APs after hardware refresh | BSSIDs/serials not synced to inventory | Cross-check controller and swap tickets |
| Corporate SSID appears in many places | Multiple valid APs sharing SSID, or neighbor using lookalike name | Check managed AP ID, security profile, client sessions |
| One user shows many MACs | MAC randomization or multiple adapters | Correlate session/EAP-TLS/MDM rather than OUI |
| 802.1X failures spike post-update | Expired CA/cert, RADIUS timeout, profile drift | Check AAA health, certs, and config drift |
| RF zone spikes in deauth alerts | Roaming, channel change, drivers, PMF mismatch, congestion | Inspect RF/AP metrics and change timeline |
| Unknown AP's RSSI swings wildly | Multipath, obstacles, sensor channel hopping | Do not infer physical movement or exact spot |
| Switch log shares MAC with external RF BSSID | AP has distinct/matching radio/uplink MAC, spoofing, or bad mapping | Verify physical port/serial and policy |
| Sensor sees suspiciously few new devices | Lost RF coverage, wrong radio mode, broken collector | Check heartbeats, survey, scan config |
| WLAN shows auth success yet firewall sees nothing | Local switching, VLAN, routing, logging vantage, policy | Trace real traffic path; do not assume no connection |
| Same case opens repeatedly | Collector retries or multiple sensors hearing same frame | Deduplicate by time/site/source preserving raw refs |
| Delayed events after WAN drop | Buffering/replay, clock skew | Correlate on event time, keep ingest time, alert on lag |
| Guest hotspot appears with zero corporate clients | Neighbor or personal hotspot | Bound investigation by authority; ignore out-of-scope networks |

### 13.3. Diagnostic sequence on alerts

~~~text
Alert "unknown wireless device"
  |
  +-- Sensor/radio/collector healthy and clocks synced?
  |      |
  |      +-- No: fix telemetry gap first
  |
  +-- Event is beacon/probe or authenticated session?
  |      |
  |      +-- RF only: check inventory, security profile, site
  |      |
  |      +-- Session: check RADIUS, NAC role, device identity
  |
  +-- Evidence AP/client connects to org LAN?
  |      |
  |      +-- Not yet: never mark wired rogue / compromise
  |      |
  |      +-- Yes: verify port, VLAN, DHCP, policy, asset
  |
  +-- Unplanned path to sensitive assets?
  |      |
  |      +-- Yes: prioritize scoped authorized containment
  |      |
  |      +-- No/unproven: monitor, clarify owner and evidence
  |
  +-- Log decision, verify impact, tune detections
~~~

### 13.4. Separating WLAN, DNS, and application failures

A client might:

1. See Corp-Secure.
2. Associate with a managed AP.
3. Pass 802.1X and get a role/VLAN.
4. Obtain IP/DNS via DHCP.
5. Resolve an internal service hostname via DNS.
6. Establish TCP/TLS to the API.
7. Receive HTTP 403 from the application.

These are **independent steps**. Failure at step 7 does not make the device a rogue or mean WPA3/802.1X broke; application authorization may be working properly. Conversely, Corporate WLAN auth success does not entitle a client to read a database. Combine NAC/firewall/IDS/DNS/application logs to pinpoint the exact layer.

### 13.5. Protecting monitoring data

Records containing MACs, usernames, locations/sensors, timestamps, and movement history reflect user habits. Policy should:

- Collect **minimal data** required for detection, response, and risk audit.
- Bind retention and access control to purpose (operations, SOC, investigation).
- Pseudonymize/mask aggregate reports lacking need for raw identities.
- Audit queries/exports of identifying data and restrict location analytics.
- Avoid storing passwords, EAP secrets, packet payloads, or credentials unnecessarily in telemetry.
- Use RF data strictly from authorized areas, never running unauthorized personal tracking.

Seeing an “unknown” device grants administrators no right to harvest arbitrary personal data from bystanders. Every step must align with approved policy and security purpose.

## 14. Comprehensive lab: verifying unknown devices using synthetic events

This lab uses **synthetic event data** only so learners practice SIEM/WIDS correlation without creating spoofed APs, sniffing third parties, sending deauths, or probing unauthorized networks.

### 14.1. Lab topology and expected policy

~~~text
Area HN-F3:
  Managed AP:
    AP-F3-014 (serial LAB-AP-014)
    Corp-Secure BSSID 02:1A:2B:3C:40:10
    Guest       BSSID 02:1A:2B:3C:40:11
    Wired uplink sw-f3-02 port 1/0/14 (approved)

  RF sensor:
    rf-sensor-f3-02

  Corporate WLAN:
    Approved WPA2/WPA3-Enterprise policy
    RADIUS + NAC role Corp
    Only properly authorized workloads/users reach internal APIs

  Guest WLAN:
    Isolated guest VLAN 230
    Blocked from Management/Data zones

  IoT WLAN:
    IoT role allowed to IoT broker on approved port only

  New detection:
    BSSID 02:7A:30:40:50:66 broadcasting Corp-Secure (missing from inventory)
~~~

**Do not treat lab MAC addresses as real-world identity proof.** Managed APs emit multiple BSSIDs, RF BSSIDs need not match Ethernet MACs, and no universal safe 1:1 mapping exists between both MAC types across all gear.

### 14.2. Input event dataset

~~~json
[
  {
    "id": "L01",
    "time": "2026-11-28T03:00:00Z",
    "source": "wids",
    "sensor": "rf-sensor-f3-02",
    "site": "HN-F3",
    "event": "ap_seen",
    "ssid": "Corp-Secure",
    "bssid": "02:7A:30:40:50:66",
    "security_profile": "different_from_corporate_baseline",
    "rssi_dbm": -60
  },
  {
    "id": "L02",
    "time": "2026-11-28T03:00:10Z",
    "source": "controller_inventory",
    "site": "HN-F3",
    "event": "inventory_check",
    "bssid": "02:7A:30:40:50:66",
    "managed_match": false
  },
  {
    "id": "L03",
    "time": "2026-11-28T03:01:00Z",
    "source": "switch",
    "site": "HN-F3",
    "event": "unapproved_device_link",
    "switch_id": "sw-f3-02",
    "port": "1/0/22",
    "vlan": 120,
    "physical_device_verified": false,
    "bssid_to_wired_device_mapping": "unknown"
  },
  {
    "id": "L04",
    "time": "2026-11-28T03:02:00Z",
    "source": "radius",
    "event": "authentication_failure",
    "client_mac": "02:10:20:30:40:50",
    "ssid": "Corp-Secure",
    "reason": "certificate_expired",
    "client_identity": "lab-device-42"
  },
  {
    "id": "L05",
    "time": "2026-11-28T03:02:10Z",
    "source": "mdm",
    "event": "managed_device_record",
    "device_id": "lab-device-42",
    "certificate_status": "renewal_pending",
    "owner": "training-lab-user"
  },
  {
    "id": "L06",
    "time": "2026-11-28T03:03:00Z",
    "source": "wids",
    "sensor": "rf-sensor-f3-02",
    "site": "HN-F3",
    "event": "ap_seen",
    "ssid": "Visitor-WiFi",
    "bssid": "02:EE:20:30:40:50",
    "rssi_dbm": -71
  },
  {
    "id": "L07",
    "time": "2026-11-28T03:03:10Z",
    "source": "approved_event_calendar",
    "site": "HN-F3",
    "event": "approved_vendor_demo",
    "ssid": "Visitor-WiFi",
    "valid_until": "2026-11-28T05:00:00Z",
    "owner": "facilities-and-network"
  },
  {
    "id": "L08",
    "time": "2026-11-28T03:04:00Z",
    "source": "firewall",
    "event": "deny",
    "source_vlan": 230,
    "destination_zone": "management",
    "protocol": "tcp",
    "destination_port": 443,
    "policy_id": "GUEST-MGMT-DENY"
  },
  {
    "id": "L09",
    "time": "2026-11-28T03:04:30Z",
    "source": "collector_health",
    "event": "missing_heartbeat",
    "observer_id": "rf-sensor-f2-01",
    "site": "HN-F2",
    "last_seen": "2026-11-28T02:45:00Z"
  },
  {
    "id": "L10",
    "time": "2026-11-28T03:05:00Z",
    "source": "controller",
    "event": "authenticated_client",
    "client_mac": "02:99:88:77:66:55",
    "identity_verified": "lab-device-99",
    "ssid": "Corp-Secure",
    "assigned_role": "Corp"
  },
  {
    "id": "L11",
    "time": "2026-11-28T03:06:00Z",
    "source": "controller",
    "event": "authenticated_client",
    "client_mac": "02:99:88:77:66:56",
    "identity_verified": "lab-device-99",
    "ssid": "Corp-Secure",
    "assigned_role": "Corp",
    "note": "device profile changed; certificate binding verified in lab"
  }
]
~~~

All records are **synthetic**; specifically, `"physical_device_verified": false` in L03 indicates **there is no proof yet that port 1/0/22 hosts the AP bearing L01's BSSID**. Proximity in time and site triggers investigation, never automatic merging into one physical object.

### 14.3. Expected correlation outcomes

| Case group | Events | Accurate interim conclusion | Next actions |
| --- | --- | --- | --- |
| **CASE-A: SSID impersonation suspected** | L01 + L02 | RF AP broadcasts Corp-Secure with altered profile, absent from inventory | Check RF/site, controller, client associations, owner; never declare confirmed evil twin |
| **CASE-B: wired attachment unapproved** | L03 | Switchport holds unapproved device; linkage to CASE-A unproven | Verify asset/uplink/port via admin tools and onsite; evaluate VLAN |
| **CASE-C: client auth failure needing support** | L04 + L05 | Managed device awaiting certificate renewal; no intrusion evidence | Follow PKI/MDM workflow, renew cert, verify auth afterward |
| **CASE-D: scheduled temporary AP** | L06 + L07 | Valid event calendar entry matches SSID/site/time; still verify real owner | Link event ticket, track through expiry; never blanket-trust all BSSIDs sharing SSID |
| **CASE-E: segmentation functioning** | L08 | Guest→management denied by firewall rule | Retain verification log; inspect if source persistently probes |
| **CASE-F: blind spot** | L09 | HN-F2 sensor missed heartbeat; monitoring gap exists | Restore sensor/collector and document coverage gap |
| **CASE-G: client MAC rotated** | L10 + L11 | Same verified lab identity despite MAC change | Avoid duplicate incidents; retain both sessions with timestamps |

**Most notable nuance:** CASE-A and CASE-B might connect, yet **lack trustworthy mapping**. Even though CASE-B is an unapproved wired attachment needing policy handling, it does not prove CASE-A sits on that exact port.

### 14.4. Correlation pipeline pseudocode

~~~text
input:
  RF observations
  controller and NAC sessions
  managed AP inventory and asset registry
  switch port records
  RADIUS/MDM records
  approved changes
  health telemetry

for event in event_time_order:
    validate_source_and_schema(event)
    normalize_time_and_site(event)
    preserve_raw_event_reference(event)

    if event.type == ap_seen:
        check_managed_inventory(event.bssid, event.site, event.time)
        check_expected_ssid_security_profile(event.ssid, event.site)
        create_rf_observation_if_unknown()

    if event.type == authenticated_client:
        join_using_verified_session_and_device_identity()
        do_not_assume_mac_equals_person()

    if event.type == unapproved_device_link:
        create_wired_attachment_case()
        require_verified_physical_or_controller_mapping()
        before_claiming_same_device_as_rf_observation()

    if event.type == missing_heartbeat:
        raise_telemetry_health_case()

before_containment:
    confirm_authorized_asset_and_network_scope()
    assess_business_dependencies_and_impact()
    require_appropriate_approval()
    record_rollback_and_success_criteria()
~~~

Pseudocode is language- and SIEM-agnostic. Multi-sensor deployments need **event deduplication, late-event handling, clock-skew tolerance, enrichment provenance**, and clear separation between “missing data” and “zero events.”

### 14.5. Detection test suite

| Test | Synthetic data and variations | Expected result |
| --- | --- | --- |
| DT01 | Only L01, missing controller inventory | Classify **unknown AP**, never assert wired rogue |
| DT02 | L01 + L02 | Alert unknown AP with suspicious SSID/profile, keep evidence |
| DT03 | L01 + L03 with unverified physical mapping | **Two independent cases**, never auto-merged into one device |
| DT04 | Add confirmed onsite mapping linking L01–L03 | Elevate wired rogue AP confidence post-review |
| DT05 | L04 + L05 | Route to PKI/MDM support instead of flagging brute-force |
| DT06 | L06 + L07 with active ticket | Classify approved **upon owner check**, never permanently suppress |
| DT07 | L07 expired while L06 continues broadcasting | Reopen review / decommission if owned |
| DT08 | L08 | Log Guest→Management deny, never declare compromise |
| DT09 | L09 | Raise sensor health alert and record coverage gap |
| DT10 | L10 + L11 with verified identity binding | Link to same asset cleanly while keeping two sessions |
| DT11 | L01 retried twice by sensor | Deduplicate RF event while preserving sight count and sensor |
| DT12 | L03 ingested 20 minutes late | Correlate by event time and log ingest delay |
| DT13 | L01 appears at two sites due to bad sensor metadata | Flag data-quality anomaly; never infer instant physical teleport |
| DT14 | Unknown client tries auth and receives RADIUS reject | Zero evidence client entered Corporate role |
| DT15 | NAC assigns Corp role to non-compliant client | High-priority policy mismatch; check routes/ACLs and owner |
| DT16 | AP with different SSID plugged into production port | Still detected as wired rogue; do not filter solely on SSID match |

### 14.6. Hands-on exercise on an authorized host

On a **Windows host you manage and are authorized to inspect**, inspect local network settings:

~~~powershell
# Check WLAN connection status of the current machine.
netsh wlan show interfaces

# View networks scanned and listed by the OS.
netsh wlan show networks mode=bssid

# Check IP and DNS on authorized interfaces.
ipconfig /all
~~~

These commands do not guarantee full RF visibility like dedicated WIDS, and OS/drivers may omit BSSID/PMF details. **Never use local BSSID lists to guess who owns an AP or which room it sits in.** Active scanning in regulated environments must obey infrastructure rules and permissions.

On an authorized Linux host, depending on environment:

~~~bash
# View Wi-Fi status via NetworkManager on your machine if available.
nmcli device status
nmcli device wifi list

# View local IP addresses and routes.
ip address show
ip route
~~~

Not every Linux system runs NetworkManager or a scan-capable Wi-Fi card. Viewing Wi-Fi lists triggers standard driver-managed scans—not full packet capture or attempting to authenticate against unfamiliar APs.

### 14.7. Post-lab analysis questions

Write a one-page analysis:

1. Which events are **RF observations**, and which are **authentication evidence** or **wired network links**?
2. Is there sufficient proof to call L01 a **wired rogue AP**? Which evidence is missing?
3. Does L04 prove the client is compromised or password-spraying? What benign causes deserve checking?
4. Should WIPS immediately disconnect L06? How do tickets and ownership govern this?
5. Why should L10 and L11 share an asset ID while retaining two separate connection sessions?
6. If L09 persists, can you claim “floor 2 has no unknown APs”?
7. Propose **one lawful, low-impact containment action** for CASE-B if onsite checks confirm an unauthorized box.
8. Build a **5 allow / 5 deny** test matrix across Corporate/Guest/IoT/quarantine without offensive techniques.

## 15. Practical operational scenarios

### Scenario A — Conference floor sees surge of uninventoried SSIDs

Monday morning, WIDS reports a 40% jump in unrecognized BSSIDs on the conference floor. Multiple visitor delegations and personal hotspots are active.

**Analysis:** a rise in BSSID count does not equal 40% malicious devices. Cross-check event calendars, sensor placement, SSID/security modes, active switchports, and corporate device sessions. Lacking unauthorized-access evidence, classify as expected observations and adjust site baselines. Never deauth visitor hotspots.

### Scenario B — Lookalike Corp-Secure AP while clients fail to connect

WIDS spots an unmanaged BSSID advertising Corp-Secure while several laptops pop certificate warnings when trying to join.

**Analysis:** investigate potential impersonation, while also checking RADIUS CA/server certificates and valid AP profile edits. Instruct endpoints **never to bypass certificate warnings**, stick to official WLAN configs, and report to IT. SOC/WLAN preserves RF evidence, inspects controllers, identity logs, and impact—never asserting credential theft without evidence.

### Scenario C — IoT printer joins production VLAN via shared PSK

Staff deploy a new printer using a shared PSK. NAC places it in a default VLAN allowing access to production servers beyond printing needs.

**Analysis:** the core risk is **excessive network privilege**, even though the printer is benign. Bring the printer through onboarding, document owner and firmware, shift to a proper IoT role/VLAN, lock firewalls strictly to approved print servers, and verify printing works. Never just toss the printer MAC onto an allowlist.

### Scenario D — WIDS flags “deauth attack” after AP upgrade

Following controller/firmware updates, older clients drop offline; disassociation events surge, and WIDS triggers an attack label.

**Analysis:** inspect PMF mandates, 802.11r roaming, channel plans, client drivers, RF load, RADIUS latency, and change tickets. If required PMF locked out legacy clients, follow an approved exception/separate-SSID plan rather than weakening global security. Never declare rogue frame injection without corroborating data.

### Scenario E — Guest Wi-Fi reaches the management dashboard

A firewall change accidentally permits Guest VLAN traffic to the admin dashboard. An unmanaged client on Guest SSID hits TCP/443 on the dashboard.

**Analysis:** segmentation failed even though APs are fully managed with no evil twin present. Inspect effective ACLs/firewalls/routing, tighten network roles, enforce MFA/authorization on the dashboard, and test both guest→management deny and corporate-admin→management allow.

### Scenario F — Sensors miss 6 GHz hotspots

An area upgrades to 6 GHz APs while older RF sensors scan only 2.4/5 GHz. Dashboards show “zero new devices.”

**Analysis:** this is a **monitoring blind spot**; zero alerts never means zero new APs. Audit band/channel hardware support, update coverage surveys, upgrade sensors/firmware, and validate using authorized test devices. Track sensor-capability metrics instead of just event counts.

### Scenario G — Client flagged “unknown” after MAC change despite unchanged identity

A corporate laptop rotates its private MAC for a Wi-Fi profile, prompting SIEM to open multiple unknown-client cases. RADIUS continues authenticating it smoothly via its valid managed certificate.

**Analysis:** update entity resolution to join on **device certificate/session ID** and timestamps, never disabling MAC randomization just to quiet alerts. Document why both sessions link to one asset; avoid joining on unverified certificate subject strings.

### Scenario H — Suspected rogue AP coincides with a new switchport

WIDS spots an unapproved AP near a utility room; a floor switch simultaneously logs a newly active port receiving a DHCP lease and an unfamiliar MAC.

**Analysis:** these are high-priority leads, yet insufficient to prove they are one device. NOC/onsite must verify port, device, uplink, VLAN, and access rights. If confirmed an unauthorized box wired to production, enforce wired NAC or disable that exact port post-impact review and approval; preserve logs to audit prior traffic.

## 16. Deployment and periodic governance checklist

### 16.1. Inventory, scope, and ownership

- [ ] Every managed AP has serial/controller ID, site/floor, per-radio BSSIDs, SSID types, and uplink port inventoried.
- [ ] Workflows exist for adding/removing APs, BYOD/IoT, contractor gear, and temporary hotspots.
- [ ] Approved SSID/security profiles documented per site across Corporate, Guest, IoT, and Management.
- [ ] Controller/firmware/AP swap procedures update inventory, policy, and detections.
- [ ] Defined boundaries for authorized RF collection/investigation and personal data policies.
- [ ] Inventory tracks owners, last verification date, authoritative source, and validity periods.

### 16.2. WLAN infrastructure and connection security

- [ ] Corporate WLAN uses suitable auth/encryption with client-side RADIUS certificate validation.
- [ ] PKI/EAP-TLS or approved Enterprise method maintains cert issuance/revocation and identity controls.
- [ ] PMF, roaming, cipher/AKM profiles, and legacy exceptions reviewed with testing.
- [ ] Guest/IoT/Quarantine isolated; default deny to unauthorized production/management zones.
- [ ] Wired switchports and AP ports enforce NAC/port policies/802.1X to curb wired rogue APs.
- [ ] AP/WLC/RADIUS/NAC/SIEM management plane enforces RBAC, MFA where appropriate, audits, and patching.
- [ ] DNS, DHCP, NAT/VPN, firewalls, and apps verified independently of Wi-Fi link status.

### 16.3. WIDS/WIPS and sensors

- [ ] Know which bands/channels each sensor scans, physical placement, mode, and cadence.
- [ ] Conducted RF surveys and tested visibility against authorized test APs, not solely heartbeats.
- [ ] Documented limits monitoring 6 GHz or multi-radio/multi-link hardware.
- [ ] Rules separate RF-only unknown APs, suspected SSID impersonation, and **confirmed wired rogue APs**.
- [ ] Correlates with controllers, RADIUS/NAC, switches, DHCP, firewalls, and inventory.
- [ ] Never treats MAC/OUI/SSID/RSSI as absolute identity proof.
- [ ] Auto-deauth/jamming disabled outside authorized scope; containment favors owned infrastructure.
- [ ] Detects offline sensors, missing channels, full queues, parser errors, and delayed logs.

### 16.4. SIEM/SOC and response

- [ ] Events capture timestamp, sensor/site, observation type, identity/session, role, and evidence source.
- [ ] Implements event-time correlation, dedup, data-quality flags, and evidence provenance.
- [ ] Rules scoped by site/risk, owner, expiring exceptions, and false-positive testing.
- [ ] Cases distinguish **observed, associated, authenticated, authorized, network reachable, and compromised**.
- [ ] Procedures cover owner checks, impact review, containment approval, and rollback.
- [ ] Never auto-blocks IPs/MACs from one raw RF alert, especially on shared endpoints or VLANs.
- [ ] Runs negative tests for Guest→Management, IoT→Production, and uncertified client→Corporate.
- [ ] MAC/location/identity logs governed by RBAC, data minimization, and allowed retention.
- [ ] Post-incidents trigger postmortems, sensor-gap checks, and rule/policy improvements.

### 16.5. Sample alert catalog

| Use case | Scope | Mandatory data | Owner | Default action |
| --- | --- | --- | --- | --- |
| Unknown AP observed | Site RF | BSSID/SSID, sensor, time, inventory | WLAN team | Open case/triage; no radio containment |
| Suspected SSID impersonation | Corporate SSID | RF profile, managed inventory, client evidence | WLAN + SOC | Investigate, warn clients per policy |
| Unapproved wired AP | LAN/uplink | Switch/NAC, physical mapping, VLAN, owner | Network + SOC | Review port containment with approval |
| Unauthorized Corporate client | WLAN auth | RADIUS session, EAP result, NAC role, time | IAM/NAC + WLAN | Reject/quarantine per policy |
| Unknown BYOD/IoT | Guest/IoT/Onboarding | Device ID/owner, role, firewall | Endpoint/IoT owner | Onboard with least-privilege network rights |
| WLAN security drift | AP/WLC config | Config diff, serial, change ticket | WLAN + Change mgmt | Controlled remediation |
| Monitoring blind spot | Sensor/WLC exporter | Heartbeat, last event, scan capability | WLAN monitoring | Restore telemetry; document affected zone |

## 17. Review questions

**Question 1.** WIDS detects Corp-Secure from an uninventoried BSSID. Is that enough to conclude a rogue AP is wired into the corporate LAN?

*Hint:* No. Separate RF signals from verified wired uplinks; SSIDs/BSSIDs can collide, be spoofed, or belong to a valid un-synced AP.

**Question 2.** How do rogue AP, evil twin, and neighbor AP differ?

*Hint:* Rogue AP is an unapproved AP, especially risky if wired internally; evil twin/impersonation tries tricking clients into mistaking it for a trusted network; neighbor AP is an unrelated adjacent network.

**Question 3.** Why can MAC counts in RF logs exceed physical device counts?

*Hint:* MAC randomization, multiple radios/BSSIDs, multiple adapters, roaming, and collector duplicate sightings.

**Question 4.** On a Corporate WLAN using 802.1X, which records confirm a client holds an authorized identity?

*Hint:* RADIUS authentication result, verified certificate/identity, NAC role, and session timestamps from trusted sources—not BSSID, SSID, or MAC alone.

**Question 5.** Does PMF stop all APs from broadcasting lookalike corporate SSIDs?

*Hint:* No. PMF protects certain management frames under valid session states; it does not authenticate SSIDs/beacons or replace server certificate validation.

**Question 6.** Why does a RADIUS authentication failure not automatically prove brute-force?

*Hint:* Expired certificates, clock skew, EAP settings, drivers, roaming, or RADIUS outages cause failures too. Inspect session history and reason codes.

**Question 7.** Why is RF scanning alone insufficient to prove a rogue AP entered the production VLAN?

*Hint:* RF sightings do not reveal uplinks; inspect switchports, wired NAC, physical mapping, DHCP/firewall flows, and zones.

**Question 8.** Once a guest connects cleanly to the Guest SSID, are they permitted to access the management dashboard?

*Hint:* Not by default. Firewall/ACL/segmentation and application authorization must enforce independently of WLAN association/authentication.

**Question 9.** Why govern both wired-network ports and Wi-Fi endpoints?

*Hint:* Unapproved APs plugged into the LAN bypass WLAN controllers/NAC; properly connected Corporate clients can still pose risks if roles or app rights are too broad.

**Question 10.** An unknown AP shows strong RSSI in a conference room. Can you conclude it belongs to the person nearest the sensor?

*Hint:* No. RSSI varies with power, obstacles, multipath, and antennas; never use it as identity proof or exact positioning.

**Question 11.** WIDS fires zero alerts for hours. Can you state the area has zero unknown devices?

*Hint:* Only once sensor/collector health and coverage are verified; “no alerts” does not equal “no events.”

**Question 12.** Why avoid auto-transmitting deauths to block every unfamiliar hotspot around headquarters?

*Hint:* Risks disrupting third-party networks, breaking regulations, and causing outages; intervene solely within owned infrastructure/authority, favoring network/identity containment.

**Question 13.** If a Wi-Fi client reaches the Corp VLAN yet receives HTTP 403 from an API, should you fix the WLAN or the API?

*Hint:* Identify the rejecting layer first. HTTP 403 may be working application authorization rather than a Wi-Fi bug.

**Question 14.** Why does a laptop with a rotated MAC still authenticate under EAP-TLS as the same asset?

*Hint:* The host rotated its private MAC while its verified certificate/device identity remained stable per session.

**Question 15.** An IoT client joins using the right PSK and needs the production database. Is it authorized?

*Hint:* No. PSK/association does not grant DB authorization or firewall access; open only approved flows.

**Question 16.** Is 2.4/5 GHz monitoring sufficient once the organization turns on 6 GHz?

*Hint:* Cannot be assumed. Verify sensor hardware, channel coverage, scan modes, radio regulations, and coverage footprints.

**Question 17.** Why are an RF sighting on floor 3 and a newly active switchport on floor 3 insufficient to prove they are the same box?

*Hint:* Time and floor proximity lack reliable physical mapping between BSSID and uplink MAC/port; verify via controller or onsite asset check.

**Question 18.** Which data should be retained for investigations without over-collecting user personal info?

*Hint:* Event time, sensor source, verified identity when needed, session/role/zone, rule/action, evidence IDs; redact secrets and limit location/identity retention.

## 18. Summary

- **Monitoring unknown devices** is an **observation, identity-verification, permission-checking, and network-boundary** discipline—not just listing overheard SSIDs or MACs.
- **Unknown does not mean malicious.** Distinguish managed APs, neighbor APs, uplink-confirmed rogue APs, suspected evil twins, unauthorized clients, BYOD, and IoT via evidence.
- **WIDS/WIPS and RF sensors** reveal radio signals within designed coverage; proving LAN entry requires matching controller/NAC/RADIUS/switch/DHCP/firewall evidence.
- **SSID, BSSID, RSSI, OUI, and MAC** carry identification limits; MAC randomization, multi-radios, multi-BSSIDs, and roaming cause false positives. Prefer **verified identities/sessions** for attribution.
- **802.1X/EAP-TLS, WPA2/WPA3, certificate checks, PMF, VLANs/roles, and microsegmentation** act as independent defensive layers alongside monitoring. PMF does not stop all SSID spoofing, and joining Wi-Fi never replaces app authorization.
- **SIEM correlation** requires event time, source provenance, asset owners, session identities, network paths, rule actions, and data-quality flags. Silent sensors may reflect coverage gaps.
- **Safe responses** rely on account governance, NAC/quarantine, switchports, ACLs, or approved onsite checks on owned infrastructure—never unauthorized deauth/jamming of external networks.
- **Continuous operations** require owned inventory, site baselines, allow/deny testing, sensor updates across bands/firmware, health alerts, change control, and personal data protection.
- **The best outcome** is not the count of blocked “unknown devices,” but accurately **distinguishing real risk, verifying evidence, closing unauthorized paths, and sustaining availability for legitimate WLAN users**.
