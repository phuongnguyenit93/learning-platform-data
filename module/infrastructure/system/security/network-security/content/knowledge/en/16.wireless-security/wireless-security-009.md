# Management Frame Protection (PMF): protecting management frames in Wi-Fi networks

Within the **Wireless security** chapter of the **SECURITY_NETWORK_SECURITY** module, **Management Frame Protection (MFP)**—commonly called **Protected Management Frames (PMF)**—protects key **802.11 management frames** from spoofing or tampering over the wireless medium. Originating in **IEEE 802.11w**, it was later folded into mainstream IEEE 802.11 revisions.

When a user joins Wi-Fi, connectivity involves more than IP data packets. Access points (APs) and endpoints also exchange **management frames** to discover networks, establish links, maintain state, and tear down connections. If certain management frames go unauthenticated, someone within radio range can attempt to forge disconnect messages or disrupt client operation.

**PMF narrows that attack surface**, yet does not protect every Wi-Fi frame, does not stop radio-frequency jamming, and does not replace network authentication, VLAN segmentation, firewalls, VPNs, IDS/IPS, DNS protection, or identity controls. Evaluating effectiveness requires knowing **which frames are protected, when keys are established, whether the client negotiates PMF, and whether the AP enforces optional or required mode**.

After this lesson, you will be able to:

- Distinguish **management, control, and data frames** in IEEE 802.11.
- Identify PMF's role for **deauthentication, disassociation**, and **robust action frames**.
- Explain **MFPC** and **MFPR** capabilities in RSN, and distinguish PMF disabled, capable/optional, and required modes.
- Understand at a systems level how PMF uses per-session key protection, **BIP/IGTK**, integrity/anti-replay checks, and **SA Query**.
- Evaluate compatibility across **WPA2, WPA3, enterprise Wi-Fi, guest, and IoT**, including transition-mode config risks.
- Build verification suites using **AP/WLC logs, RSN Information Elements, 802.11 packet captures, and RF health stats**.
- Recognize PMF's limits against **evil twins, RF jamming, rogue APs, roaming bugs, and non-link-layer attacks**.

## 1. What role do management frames play in Wi-Fi?

IEEE 802.11 groups radio frames into three primary categories:

| Frame group | Examples | Function |
| --- | --- | --- |
| **Management** | Beacon, Probe Request/Response, Authentication, Association, Reassociation, Deauthentication, Disassociation, Action | Discover SSIDs/APs, establish and coordinate link state |
| **Control** | ACK, RTS/CTS, Block Ack, and standard/feature control frames | Coordinate medium access and MAC-layer acknowledgments |
| **Data** | 802.11 data frames carrying IP, ARP, or other payloads | Transport user/application data |

When a laptop joins a network, it observes beacons, sends probes, performs 802.11 authentication matching the security mode, associates, runs a key handshake, and then sends data frames.

~~~mermaid
sequenceDiagram
    participant C as Wi-Fi client (STA)
    participant A as Access Point (AP)
    A-->>C: Beacon / network info
    C->>A: Authentication and Association
    A-->>C: Association Response
    C->>A: Key establishment per RSN/WPA
    A-->>C: Key establishment complete
    Note over C,A: PMF negotiated and appropriate keys ready
    C->>A: Data frames / protected robust management
    A-->>C: Data frames / protected robust management
~~~

This diagram shows **conceptual** stages rather than every variant of WPA2-Enterprise, WPA3-SAE, roaming, or 802.1X. Notably, **PMF does not automatically protect every message the moment a client spots a beacon**: integrity verification for robust management frames relies on an active security association and established keys.

### 1.1. How do deauthentication and disassociation differ?

- **Deauthentication** announces that the 802.11 authentication relationship is no longer valid; the client generally must repeat required network-joining steps.
- **Disassociation** announces that the association relationship is no longer valid; exact impact and recovery vary by state and implementation.
- **Action frames** carry many supplemental management functions. Only subtypes classified by the standard as **robust management frames** fall under baseline PMF protection.

An AP has legitimate reasons to disconnect a client—such as policy updates, session timeouts, or operational needs. The security issue is that **unauthenticated disconnect frames can be spoofed** if PMF is disabled or unnegotiated.

### 1.2. Why are unprotected management frames a risk?

Over the air, nearby actors can observe transmissions without plugging into a switch. An unauthenticated management frame can carry source/destination MACs looking just like frames sent by the AP or client.

If a client or AP trusts a forged **deauthentication/disassociation** frame, consequences can include:

1. **Service disruption:** the client drops Wi-Fi, interrupting calls or active sessions.
2. **Repeated reconnections:** consumes roaming, authentication, and key-setup cycles, causing flaky UX.
3. **Enabling follow-on scenarios:** pushes the client to hunt for other APs or retry connecting. Further impact depends on auth configs, client policies, and upper-layer defenses.
4. **Investigation noise:** logs fill with disconnect/connect churn easily mistaken for RF, firmware, DHCP, or roaming issues.

This is not proof an attacker read HTTPS payloads or hijacked accounts. **Link-layer disconnection** and **application data compromise** are distinct outcomes.

## 2. What does PMF/802.11w protect?

**Protected Management Frames** adds **source authenticity, integrity protection, and replay protection** for a set of **robust management frames** defined in 802.11. Certain unicast frames also gain payload confidentiality via the negotiated cipher.

### 2.1. Which frames does PMF typically protect?

| Frame type | How baseline PMF handles it | Notes |
| --- | --- | --- |
| **Deauthentication** after proper PMF link setup | Robust management; protected/verified per PMF mechanism | Spoofed frames lacking valid protection are not trusted as disconnects |
| **Disassociation** after proper PMF link setup | Robust management; protected/verified | Does not mean clients will never drop for other reasons |
| **Certain Action frames** classified as robust | Protected when within standard scope and PMF state | Not every Action frame subtype is robust |
| **Standard Beacon** | **Not protected by baseline 802.11w PMF** | Newer beacon protection mechanisms, if present, require separate checking |
| **Probe Request/Response** | Outside baseline PMF robust frame set | Broadcast SSID/capabilities remain unauthenticated initial info |
| **Initial Authentication/Association** | Not protected by post-setup PMF | Early anti-spoofing relies on other mechanisms and standard handling |
| **Control frames / RF interference** | Outside direct PMF protection scope | Channel congestion, jamming, and physical issues need other controls |
| **Data frames** | Protected by the connection's data encryption/security suite | Not called PMF; related yet distinct purpose |

**Robust management frame** is a precise technical term in the standard, not “any management frame that looks important.” When analyzing a specific subtype, consult the IEEE 802.11 specification revision and device/AP enforcement behavior.

### 2.2. Unicast vs. broadcast/multicast differ

For **unicast robust management frames**, the AP and client use the negotiated pairwise connection protection (e.g., CCMP/GCMP families).

For **group-addressed robust management frames**, per-client unicast keys cannot apply directly. The **Broadcast/Multicast Integrity Protocol (BIP)** paired with the **Integrity Group Temporal Key (IGTK)**—or corresponding standard suite algorithms/keys—lets receivers verify integrity/origin and replay protection on eligible group frames.

Key distinctions:

- **Integrity protection** detects tampered frames or frames not generated by a valid key holder.
- **Replay protection** prevents re-injecting an already-accepted frame to cause unauthorized disruption.
- **Payload confidentiality** depends on frame type and method; do not assume PMF-protected group frames are encrypted.
- Observing a **Protected** bit or cryptographic check field in a capture must be evaluated alongside **frame subtype, cipher, and session state**.

PMF **is not a guarantee that the AP or OS is bug-free**. A compromised key holder can still emit cryptographically valid frames; PMF checks only creation/modification rights under the key context.

## 3. How do AP and client negotiate PMF?

APs and clients advertise PMF capabilities in **Robust Security Network (RSN)** fields, including capability bits commonly termed:

- **MFPC (Management Frame Protection Capable):** the device advertises it is **capable** of supporting PMF.
- **MFPR (Management Frame Protection Required):** the device/connection policy mandates PMF **must be used**.

These bits sit in the **RSN Capabilities** of connection security announcements. Never assume merely advertising a capability bit in beacons authenticates the entire client exchange.

### 3.1. Disabled, optional, and required

| Admin-selected SSID mode | Direction/intent | Non-PMF client | PMF-capable client |
| --- | --- | --- | --- |
| **Disabled** | SSID does not use PMF for links | Connects if other security conditions match | Connects, yet gets no PMF on this SSID |
| **Capable / Optional** | AP supports PMF without forcing every client | Connects per allowed mode without PMF | Negotiates and uses PMF if compatible |
| **Required / Mandatory** | AP requires PMF for links on this SSID | **Cannot complete compatible connection** due to missing PMF | Connects if auth method, cipher, and other conditions align |

This is a **conceptual** table. Outcomes also depend on WPA2/WPA3 settings, ciphers, driver/firmware versions, and how controllers name options. Some UIs say “Protected Management Frames: Disabled/Capable/Required”; others use “Optional/Mandatory.”

**Setting MFPR without matching MFPC is an inconsistent state**; never treat it as a valid operational configuration.

### 3.2. Negotiation example

~~~text
SSID CORP (WPA2-Enterprise, example):
  AP: PMF Capable = true, PMF Required = true

Client A: PMF Capable = true
  => PMF requirement compatible; still must pass remaining security auth.

Client B: PMF Capable = false
  => Fails SSID CORP's PMF requirement.

SSID LEGACY (example):
  AP: PMF Capable = true, PMF Required = false
  Client B: PMF Capable = false
  => Can be accepted under remaining conditions,
     yet Client B's link lacks PMF.
~~~

A client failing to join a required SSID **does not prove** the client is under attack. It may simply be **feature incompatibility**. Check AP/WLC association/rejection reason logs and client driver status before hurriedly punching a security exception.

### 3.3. Conceptual sequence

~~~mermaid
sequenceDiagram
    participant C as Client / STA
    participant A as AP / WLC
    A-->>C: Beacon with RSN/PMF capabilities
    C->>A: Association with RSN capabilities
    A-->>C: Check policy and capabilities
    alt PMF required yet client unsupported
        A-->>C: Association rejected
    else Security methods compatible
        C->>A: Authentication and appropriate key setup
        A-->>C: Complete required key establishment
        Note over C,A: Robust management frames protected under PMF
        A-->>C: Protected disassociation if disconnect genuinely needed
    end
~~~

Simplified sequence. In WPA2-Enterprise, 802.1X/EAP and key establishment follow specific steps; WPA3-Personal uses SAE. RSN information inside association is not a standalone digital signature; **protecting robust frames after key setup** is PMF's primary objective.

## 4. Key mechanics and verifying protected frames

### 4.1. PMF does not introduce a separate “Wi-Fi password”

PMF builds on RSN mechanisms and keys **already established for the AP–client security session**. Users never type a separate “PMF password”; what matters is that the AP, client, and security mode support the right ciphers/keys.

In typical WPA2/WPA3 deployments, connection key establishment derives keys for data frames and protected management frames. **Exact key hierarchy and algorithms** depend on standard revision, cipher suite, and implementation.

### 4.2. Unicast robust management handling

For a robust management frame sent **specifically to a PMF-negotiated client**, the receiver checks:

1. Does this frame subtype require protection in the current session state?
2. Does the frame carry valid protection matching the negotiated security suite?
3. Do cryptographic and **freshness/anti-replay** checks pass?
4. Is the frame valid for the active association/peer state?

If protection checks fail, an **unprotected or forged deauthentication frame** must not tear down the client's session while PMF is active.

Packet loss can still happen from weak RF or device resets even though an attacker cannot forge a valid deauth. Thus, **PMF protects whether a management frame is trusted**, rather than guaranteeing an unbreakable radio link at any cost.

### 4.3. BIP and group-addressed frame keys

**BIP** protects eligible group-addressed robust management frames. Frames carry an integrity check (MIC) and replay-control fields per cipher suite; **IGTK** is the group key protecting those frames in matching PMF configs.

Keep in mind:

- A **group key** does not prove individual user identity; it is managed across the AP and authorized group clients.
- Group key management/rotation must stay synced with session state, key rotation, and roaming.
- Verification algorithms can belong to **BIP-CMAC or BIP-GMAC** families depending on environment/cipher; never assume every device uses the exact same algorithm.
- **Beacon protection** in newer Wi-Fi generations can use distinct mechanisms; never lump all beacons under “BIP-protected” merely because an SSID enables 802.11w PMF.

### 4.4. What is SA Query?

**Security Association (SA) Query** is a mechanism in 802.11 management protection used to verify whether a peer **still maintains an established security association** when checking association state—for example, when a conflicting (re)association arrives for an already PMF-protected association.

Instead of blindly trusting an event that would drop the existing link, the device can run a protected SA Query exchange carrying a **transaction identifier and timeout** to confirm the live peer. Exact triggers, timeouts, and messages depend on the standard and implementation.

Never describe SA Query as **something running before every deauth packet** or as a cure for every DoS. PMF and SA Query both harden connection-state trustworthiness, yet cannot prevent spectrum congestion, AP power loss, or buggy firmware.

## 5. Relationship among PMF, WPA2, and WPA3

### 5.1. WPA2 can use PMF

**PMF is not exclusive to WPA3.** A **WPA2-Personal** or **WPA2-Enterprise** network with compatible hardware/firmware/clients can support PMF—even enforcing **PMF required** if every connecting device supports it.

Never assume “this network runs WPA2 so it has no PMF.” Similarly, using AES-CCMP for **data frames** does not prove robust management frames are protected; inspect **actual per-client PMF negotiation**.

### 5.2. WPA3 and PMF

In **Wi-Fi CERTIFIED WPA3** profiles, PMF is a core security requirement. Pure WPA3 networks and compliant devices are designed to use PMF; real-world behavior still depends on clients, firmware, Personal/Enterprise mode, and cipher suites.

Often-confused concepts:

- **SAE** in WPA3-Personal is a password-based key-establishment/auth method with specific security properties; **SAE is not PMF**.
- **802.1X/EAP-TLS** provides Enterprise identity authentication; **EAP-TLS is not PMF**.
- **PMF** protects robust management frames after proper link security setup; it **does not validate RADIUS certificates** or shield application payloads from unrelated threats.

A secure WLAN pairs **proper network identity, appropriate auth, data encryption, PMF, post-association access policy, and monitoring**.

### 5.3. WPA2/WPA3 transition mode and compatibility

In a **transition mode** admitting both WPA2 and WPA3 devices, clients can use **different security methods** within one compatibility broadcast. Some transition configs allow optional PMF for WPA2 links while WPA3 links enforce profile protections.

Consequences:

1. **Never infer from an SSID labeled “WPA2/WPA3” that every client uses PMF.**
2. Older clients can still attach without PMF when allowed for compatibility.
3. Transition mode exposes a **downgrade/compatibility** surface requiring assessment; anti-downgrade capabilities vary by standard, firmware, and client policy.
4. When all devices support it, **WPA3-only with PMF required** makes policy verification far cleaner.
5. When legacy gear must remain, **isolate the group and restrict permissions** rather than weakening the entire corporate SSID.

Never enable or disable transition mode based solely on a “connections succeeded” metric; measure **actual per-session security modes**, unsupported-device ratios, roaming impact, and data risk.

## 6. Threat model: what does PMF stop and not stop?

| Threat / scenario | How PMF reduces risk | What still requires other controls |
| --- | --- | --- |
| **Forged deauthentication** to a PMF-enabled STA | Robust frames lacking valid protection/auth are rejected as trusted disconnects | RF jamming, hardware faults, pre-key windows still apply |
| **Forged disassociation** post-PMF setup | Equivalent protection for disassociation within scope | Legitimate disconnects or session timeouts still occur |
| **Spoofing certain robust Action frames** | Verifies origin, integrity, and replay per subtype/cipher | Non-robust frames may sit outside PMF scope |
| **Replaying protected management frames** | Freshness/counter checks drop invalid replays | Does not fix logic/firmware bugs or protect app payloads |
| **Evil twin / rogue AP** | Does not detect or authenticate all impersonating APs | 802.1X + cert validation, proper WPA3/SAE, WIDS/WIPS, AP inventory |
| **Spoofing initial beacons/probes** | Baseline PMF does not authenticate all pre-link ads | Beacon protection if supported; client/SSID config and RF monitoring |
| **RF jamming / interference** | Does not stop channel saturation or radio noise | RF monitoring, channel/power planning, AP placement, interference hunting |
| **Rogue DHCP, DNS redirection** | Does not govern IP, gateway, or resolver post-association | DHCP snooping, RA Guard, DNS protection, VLAN segmentation, firewall |
| **Lateral movement on Wi-Fi** | Does not directly limit traffic between clients and services | 802.1X/NAC, dynamic VLANs, client isolation, firewall/ZTNA |
| **Credential phishing or weak apps** | Does not replace application auth or TLS | MFA, certificate checks, EDR, WAF, and app hardening |

### 6.1. PMF is not anti-jamming technology

Jamming or environmental interference can occupy the channel, drown out AP signals, or cause ACKs to fail. **No forged deauthentication frame needs to be accepted** for connections to drop under poor channel conditions. Thus, a report that “PMF is on yet Wi-Fi still dropped” does not prove PMF was bypassed.

Relevant metrics include **RSSI, SNR, channel utilization, retransmissions, radio errors, AP reboot/roam events**, and suspicious management frame counts. A bare “client disconnected” log is never enough to blame forged frames.

### 6.2. PMF does not authenticate the whole discovery phase

Standard **beacons** and **probe responses** carry SSID, BSSID, and security capabilities; most discovery occurs **before session keys exist**. A rogue AP can broadcast the exact same SSID or lookalike capabilities.

Trustworthy network selection relies on **proper authentication**, specifically:

- **WPA2/WPA3-Enterprise:** devices must verify the **EAP/RADIUS server certificate and expected domain/server name** per managed policy; avoid allowing “trust any certificate.”
- **WPA3-Personal/SAE:** enforce proper security profiles, strong passwords, and avoid profiles silently downgrading to weaker methods.
- **Managed endpoints:** distribute Wi-Fi configs via MDM/management, block auto-join to unfamiliar SSIDs, and govern allowed networks.
- **WIDS/WIPS:** spot unknown APs/BSSIDs, SSID impersonation, and coverage anomalies via RF monitoring.

PMF is a **link-state protection layer**, not an absolute cryptographic authenticator for beacons.

## 7. Enterprise Wi-Fi architecture: SSID design and PMF policy

Suppose an organization serves four user groups:

~~~mermaid
flowchart TD
    U["Managed laptops & phones"] --> C["CORP SSID / suitable WPA3-Enterprise or WPA2-Enterprise"]
    I["Legacy IoT devices"] --> T["Separate IoT SSID / controlled compatibility policy"]
    G["Visitors"] --> V["GUEST SSID / protection suited to client capabilities"]
    M["Operations staff"] --> O["ADMIN SSID or approved management path"]
    C --> A["AP / WLC / WLAN policy"]
    T --> A
    V --> A
    O --> A
    A --> F["Segmentation / Firewall / NAC"]
    F --> S["Apps / DNS / Internet per privilege"]
    A -. "PMF, association, RF, reason codes" .-> L["Wireless monitoring / SOC"]
    F -. "Session / DNS / traffic logs" .-> L
~~~

SSIDs, VLANs, and addresses are chosen **by threat model**; not every SSID requires a 1:1 VLAN, nor do all vendors expose identical controls. The core rule is never letting one group's compatibility constraint weaken global access policy.

### 7.1. CORP: prefer mandatory PMF when feasible

If all corporate laptops/phones are inventoried as compatible, target policy can be:

- **WPA3-Enterprise**, or **WPA2-Enterprise with suitable encryption and PMF** matching device capabilities.
- **PMF required** on the applicable SSID or security profile.
- **EAP server certificate validation**, device management, and offboarding access revocation.
- **Dynamic VLANs/role-based access** and firewalls separating user–app–management.
- Logs for association/roaming, PMF negotiation, authentication, and anomalies.

If compatibility falls short, plan hardware/firmware upgrades and a migration roadmap; never leave “PMF optional forever” without an owner or deadline.

### 7.2. GUEST: proportionate protection policy

Guest Wi-Fi serves unmanaged external hardware with diverse PMF support. Options include:

- Use **WPA3-Personal/Enhanced Open or an appropriate security profile** where feasible, verifying profile PMF rules.
- Where legacy compatibility is needed, apply **bounded compatibility mode**, measure actual PMF session ratios, and plan upgrades.
- Enforce **client isolation**, captive portal/guest admission if needed, firewall blocking internal access, DNS/egress policy, and reasonable rate controls.

PMF does not replace isolating guests from corporate data. A guest network with PMF required that still routes to the management subnet remains broken architecture.

### 7.3. IoT/OT: never sacrifice security for compatibility blindly

An older IoT device might lack PMF or modern WPA support. If essential and not yet replaceable:

1. Record exact **model, firmware, Wi-Fi standard, and PMF support** from lab tests.
2. Create a **dedicated SSID/VLAN or microsegment**, restricting solely to needed destinations/ports.
3. Block IoT from reaching **USER, DATA, MANAGEMENT** directly without business justification.
4. Apply NAC/inventory and flow logs; control DNS and mDNS/Bonjour gateways if used.
5. Add system-level disruption resilience, RF monitoring, and a device replacement plan.
6. Set an **owner, review date, and exception expiry** for any non-PMF allowance.

Placing a non-PMF device into a dedicated VLAN **does not make its radio link PMF-protected**; it limits blast radius if disrupted or exploited.

## 8. PMF in roaming, multi-AP, and multi-controller networks

A client moving between two APs on the same SSID performs **roaming/reassociation**, combining RF, BSSID choice, security policy, key management, and session state.

~~~text
Client attached to AP-A (PMF negotiated)
      |
      | Moves / RF conditions change
      v
Client evaluates AP-B in same ESS
      |
      +-> Check security capabilities, PMF, cipher, policy
      +-> Appropriate roaming / reassociation / key management
      |
      v
Client attached to AP-B (PMF negotiated if policy requires)
~~~

**Having PMF on AP-A does not automatically prove every follow-on association to AP-B keeps identical protection**; check policy and negotiation results on target APs.

### 8.1. Factors to test

- **Consistent SSID/WLAN profiles:** APs/controllers share identical WPA/PMF/cipher policies, exceptions, and compatible firmware.
- **802.11r Fast Transition (if enabled):** client/AP FT + PMF compatibility must avoid auth loops or association failures.
- **802.11k/v and steering:** roaming helpers do not guarantee security; action frames must be evaluated by subtype and PMF state.
- **Multi-controller/mesh:** synchronized policy/key management and roaming logs; identify session handoff points.
- **RF quality:** dead spots or channel congestion trigger roams and drops even when PMF works flawlessly.

Never fix roaming glitches by “disabling PMF everywhere”; first isolate **PMF negotiation failures** from **802.1X/EAP failures, DHCP delays, RF drops, or firmware bugs**.

## 9. Monitoring PMF: reading AP/WLC logs and RF data

### 9.1. Evidence sources to collect

| Source | Fields to collect | Limitations |
| --- | --- | --- |
| **AP/WLC association logs** | SSID, BSSID, client ID/MAC, timestamp, RSN/PMF capable/required/negotiated, reason/status codes | Vendor logs may omit fields; “PMF enabled” on SSID does not show per-client state |
| **RADIUS/802.1X logs** | Auth result, protected identity, EAP method, cert validation errors if any | 802.1X success alone does not prove PMF negotiated without WLAN/session context |
| **802.11 monitor captures** | Beacon/probe/assoc RSN IE, deauth/disassoc/action, Protected bit, time, BSSID, and channel | Captures drop frames, miss other channels, and cannot decrypt payloads by default |
| **Wireless IDS/IPS / RF telemetry** | Unknown BSSID/SSID groups, suspicious management frame counts, channel utilization, interference | Pattern alerts do not prove a successful attack |
| **Client event logs** | Disconnect reasons, roaming, driver/firmware, network state | Reason codes span layers; do not independently confirm spoofing |
| **DHCP/DNS/firewall logs** | IP acquisition timing, DNS, network access, blocked requests | Post-association errors can be mistaken for PMF failures |
| **Inventory/change logs** | AP model, client firmware, WLAN profile version, PMF policy edits | Must align timestamps; current snapshots cannot explain past incidents |

### 9.2. Questions to ask on a “deauth flood” alert

1. Which **channel** was the sensor on, and which BSSID/STA and time window were observed?
2. Were the observed frames **unprotected** or **protected**? Did they arrive **before or after** PMF link setup?
3. Had the AP and client in that session **actually negotiated PMF**?
4. Did the client **actually disconnect** and reconnect, or keep passing data frames normally?
5. Were there **RF interference, roaming, AP reboots, RADIUS timeouts, or DHCP issues** at the same time?
6. Do logs/captures across **multiple sensors or endpoints** corroborate the sequence?

Many anomalous management frames **do not equal** compromised data. A solid report distinguishes **detection**, **session outcome**, and **evidence confidence**.

### 9.3. Wi-Fi packet captures differ from Ethernet captures

Capturing on an Ethernet interface behind an AP sees only **bridged/tunneled or Ethernet/IP-translated traffic**. It **does not contain over-the-air 802.11 management frames** by default.

To observe PMF at the radio layer, you need:

- An adapter supporting **monitor mode or dedicated capture radios** with compatible software/drivers.
- Tuning to the **exact channel/band** the AP and client use; roaming or channel hops can lose frames.
- Timestamps and radiotap metadata like channel, RSSI, BSSID, MAC, subtype, and frame control where supported.
- Collection authorization in a managed environment; 802.11 captures can contain device IDs and sensitive data.
- Correlation with AP/WLC and client logs, since one-sided over-the-air capture **cannot prove** whether the receiver accepted or dropped a frame.

**Illustrative** Wireshark display filters:

~~~text
# Management frames per IEEE 802.11 frame type.
wlan.fc.type == 0

# Deauthentication (management subtype 12).
wlan.fc.type_subtype == 0x0c

# Disassociation (management subtype 10).
wlan.fc.type_subtype == 0x0a

# Frames carrying the Protected bit.
wlan.fc.protected == 1
~~~

Field/filter names can change across Wireshark versions. Inspect the **RSN Information Element** in beacons/associations, check **MFPC/MFPR**, and correlate with session logs. A Protected bit or single RSN flag **cannot verify end-to-end PMF operation alone**.

**Never transmit spoofed deauthentication frames or cause interference on live production networks.** Negative scenarios can be verified via **authorized packet traces, offline simulation/PCAPs, isolated lab hardware, or vendor test modes** under safety procedures.

## 10. Diagnostic workflow when clients fail to connect or drop Wi-Fi

### 10.1. Separating failure stages

~~~mermaid
flowchart TD
    A["Client sees SSID?"] -->|No| R["Check radio, band, channel, beacons, range"]
    A -->|Yes| B["Authentication / Association succeeded?"]
    B -->|No| C["Check WPA mode, RSN, PMF required/MFPC, status codes"]
    B -->|Yes| D["Key establishment & 802.1X/SAE succeeded?"]
    D -->|No| E["Check EAP/cert, SAE, cipher, controller/client logs"]
    D -->|Yes| F["PMF negotiation / session stable?"]
    F -->|Unclear| G["Check AP/WLC session and WLAN policy"]
    F -->|Yes| H["Do IP/DHCP/DNS and access rights work?"]
    H -->|No| I["Check DHCP, DNS, VLAN, firewall, routes"]
    H -->|Yes| J["Monitor roaming, RF, reason codes, and apps"]
~~~

This diagram is a checklist; exact order varies by WPA mode and implementation. If a client reports no Internet, never retroactively blame PMF when **association and key establishment already succeeded**; check DHCP, DNS, VLAN, NAT, firewall, and routing.

### 10.2. Common symptoms

| Symptom | Possible PMF link | Other causes to inspect |
| --- | --- | --- |
| Old client cannot join after SSID switches to PMF required | Client/driver lacks PMF or compatible cipher | WPA/802.1X/cert, firmware, policy change time |
| Only one phone model drops while roaming | FT/PMF/firmware bug or mismatched WLAN profile across APs | RF coverage, steering, controller roam state |
| Logs show many deauth frames yet PMF clients stay online | Forged frames distrusted; PMF helping limit disruption | Duplicate sensors, valid traffic, RF noise |
| PMF-capable client shows PMF not negotiated | AP set optional/disabled, wrong SSID/BSSID, transition mode | Driver capability, security-mode policy, session logs |
| Connection resets after AP reboot | PMF does not protect against AP power loss/state reset | HA, hardware, firmware, RF, and backhaul |
| Client associates yet gets no IP | Not a characteristic PMF symptom | DHCP relay/snooping, VLAN, IP pool, NAC, firewall |
| Client warns “unsafe network” | Possibly tied to security policy or PMF | Certificates, security-mode mismatch, spoofed SSID, user config |

### 10.3. Handling policy changes that cause outages

1. **Gather evidence before changing:** SSID, BSSID, AP, client model/OS/driver, security profile, MFPC/MFPR, session logs, timestamps.
2. **Scope impacted group:** one model, all IoT, or broad clients? Is a firmware upgrade viable?
3. **Reproduce in lab or pilot SSID:** confirm clients join under PMF required with the right cipher and auth.
4. **Evaluate isolating exceptions:** if old gear must remain, pick a **controlled separate SSID/narrow VLAN** instead of disabling PMF for everyone.
5. **Monitor post-change:** association success, auth time, roam latency, disconnect counts, helpdesk tickets, and security posture.
6. **Conditional rollback:** apply only risk-reviewed adjustments with an owner and expiry; never turn temporary exceptions into permanent defaults.

## 11. Case study: deauthentication alerts while CORP stays healthy

### 11.1. Context

An enterprise runs **CORP** with an appropriate security mode and **PMF required**. Wireless IDS alerts on numerous deauthentication frames bearing a BSSID matching AP-CORP-07 on the active channel. Helpdesk receives a couple of connectivity tickets, yet there is no evidence of a floor-wide Wi-Fi outage.

Investigation goals: **which frames are appearing**, **which devices negotiated PMF**, and **were any clients actually disconnected by unauthenticated frames**.

### 11.2. Synthetic evidence

| Evidence | Observation | Reasonable inference | Cannot yet conclude |
| --- | --- | --- | --- |
| **E1 – WLAN config** | SSID CORP set to PMF required; policy revision logged in change history | AP configured to mandate PMF | Does not prove every session negotiated it |
| **E2 – Session log** | Client A supports PMF and completed secure association | Client A holds valid PMF context | Unknown impact of all observed frames |
| **E3 – RF capture** | Multiple deauth frames lacking valid protection; source MAC looks like AP BSSID | Suspicious frames; check integrity/sequence and timing | Matching AP MAC does not prove real AP sent them |
| **E4 – Client/AP log** | Client A keeps sending data with no matching disassociation event | No sign suspect frames dropped Client A | Does not prove all other clients are safe |
| **E5 – RF metrics** | Channel utilization rises while A's RSSI stays steady | Some level of RF load/impact exists | Insufficient to prove intentional jamming |
| **E6 – Client B log** | Client B on an optional legacy SSID disconnected during same window | Client B needs investigation; different posture than A | Does not prove the RF alert was the sole cause |

**Bounded assessment:** evidence supports that Client A used PMF and stayed connected despite suspect frames in the observed window. Client B lacked equivalent protection and requires separate investigation. Never claim “all attacks blocked” or “application breach occurred” from this single report.

### 11.3. Investigation workflow

1. **Identify the exact session:** map SSID, BSSID, AP radio, client MAC, channel, timestamp, and PMF negotiation status.
2. **Correlate frames and outcomes:** inspect deauth/disassoc/action frames, Protected flag/cryptographic context, and AP/client session events.
3. **Check RF:** examine channel utilization, interference, roaming, AP resets, and frame loss to rule out non-attack causes.
4. **Check neighboring WLANs:** do optional/legacy SSIDs have non-PMF clients? Are there shared DHCP/RADIUS/roaming glitches?
5. **Classify event:** suspicious management traffic, verified disconnect, confirmed misconfiguration, or inconclusive; record confidence.
6. **Respond per policy:** keep PMF required on CORP if tests confirm compatibility, address legacy/rogue APs or interference appropriately, and enhance monitoring.
7. **Preserve evidence:** archive logs and captures securely, redact device/user identifiers, and document collection methods plus sensor limits.

### 11.4. Study case report template

~~~yaml
case_id: WLAN-PMF-009
title: "Unprotected deauthentication frames observed near managed SSID"
environment:
  ssid: "CORP"
  security_profile: "Enterprise with PMF required"
  ap_id: "AP-CORP-07"
  channel: "Observed from authorized RF sensor"
evidence:
  - id: "E-01"
    source: "WLC client session"
    finding: "Client A negotiated PMF"
  - id: "E-02"
    source: "Authorized 802.11 capture"
    finding: "Unprotected deauth-like frames near observed BSSID"
  - id: "E-03"
    source: "Client and AP event logs"
    finding: "No matching disconnect for Client A in time window"
  - id: "E-04"
    source: "RF health telemetry"
    finding: "Interference and roaming review pending"
conclusion: "No confirmed session disruption for Client A in inspected interval"
open_questions:
  - "Impact on non-PMF clients in nearby SSIDs"
  - "Source and intent of suspicious frames"
  - "Other RF or firmware-related causes"
owner: "Wireless Network Operations / SOC"
review_trigger: "Repeated events, client outage or WLAN policy change"
~~~

This is a **hypothetical** write-up to practice evidence presentation, not a real incident.

## 12. PMF policy, change control, and rollout

### 12.1. Technical requirements template

~~~yaml
# Review policy template; not vendor-specific AP/WLC configuration syntax.
control_id: WLAN-PMF-009
objective: "Protect robust management frames for corporate clients"
service: "SECURITY_NETWORK_SECURITY"
scope:
  ssid: "CORP"
  ap_groups: ["Managed campus AP group"]
  client_groups: ["Managed laptops and smartphones"]
security:
  authentication: "Approved Enterprise profile"
  pmf_mode: "required"
  allowed_legacy_exception: "None on CORP"
  eap_server_validation: "Required for managed clients"
adjacent_controls:
  - "Approved AP and rogue AP monitoring"
  - "NAC and client identity"
  - "VLAN/role segmentation"
  - "Firewall and DNS egress policy"
  - "RF health and roaming monitoring"
validation:
  - "Compatible client associates and negotiates PMF"
  - "Unsupported client is rejected by required policy"
  - "Unprotected robust frame is not accepted as valid disconnect"
  - "Legitimate protected management operations still work"
  - "Roaming and 802.1X/SAE remain functional"
logging:
  - "WLAN profile revision and enforcement mode"
  - "Per-client negotiated security and PMF state"
  - "Association status, deauth/disassoc and RF events"
owner: "Wireless Network / Information Security"
review_trigger:
  - "AP/client firmware or security mode upgrade"
  - "New IoT onboarding or SSID policy change"
  - "New WIDS alert or unexpected disconnection trend"
~~~

### 12.2. Phased deployment

1. **Inventory:** catalog APs, WLCs, SSIDs, client models/drivers, WPA policies, PMF support, and roam-sensitive apps.
2. **Baseline:** measure association success, roam time, disconnect rate, RADIUS failures, clients lacking PMF, and noisy RF zones.
3. **Pilot:** enable required on a test SSID/AP group and managed clients; confirm real compatibility.
4. **Assess legacy:** classify un-upgradeable gear, isolate it, and set time-bound exception policies.
5. **Controlled rollout:** use maintenance windows/rollbacks for broad changes; sync profiles across APs/controllers.
6. **Verify:** measure per-client negotiated PMF, pass/fail rates, roaming, frame protection outcomes, and post-association apps.
7. **Continuous operations:** detect rogue APs/SSID impersonation, watch unusual disconnects, and regularly review optional policies and firmware.

**Never use “SSID still beacons” or “client sees Wi-Fi” as PMF success criteria.** Evidence must come from **secure association/session state and real outcomes**.

## 13. Controlled PMF test suite

Tests below apply to **isolated labs, staging WLANs, or explicitly authorized networks**. Never transmit forged frames or interference affecting out-of-scope users. Several tests can rely on archived authorized captures/logs, simulators, and vendor test modes without sending risky traffic.

| Test | Condition | Expected outcome | Evidence |
| --- | --- | --- | --- |
| **P1 – compatible client** | PMF-required SSID, PMF-capable client and security profile | Association/key setup succeeds; session has PMF | AP/WLC log, RSN IE, client status |
| **N1 – unsupported client** | Test client lacking PMF joins required SSID | Association rejected for failing requirement | Status/reason code, AP log; do not mistake for password error |
| **P2 – valid protected management** | AP executes legitimate management action in lab | Client/AP handles per PMF link and logs accurately | Scoped session log/capture, reason code |
| **N2 – unprotected robust frame** | Analyze **offline trace/fixture** of unprotected frame targeting PMF link | Compliant engine/behavior rejects frame as valid disconnect | Parser/test harness, events, and session state |
| **P3 – roaming** | PMF client moves between two properly configured APs | Roaming works; new session keeps desired posture | WLC roaming logs, auth time, connectivity |
| **P4 – WPA3-only** | Compatible device joins WPA3-only profile | Auth and PMF match profile | Connection details, AP security logs |
| **N3 – legacy isolation** | Non-PMF client tries CORP, then joins approved legacy network | CORP stays required; legacy gets restricted privileges | WLAN logs, VLAN/role, firewall tests |
| **O1 – monitoring** | Suspicious deauth frames in authorized PCAP | SOC separates alert from successful disconnects and states limits | RF log, client log, case ID |
| **P5 – business apps** | Connection succeeds, accesses valid DNS/API/VPN | No DHCP/DNS/firewall breakage after PMF policy change | App synthetic test, DHCP/DNS/flow logs |
| **R1 – rollback** | Pilot uncovers gear needing special support | Clean rollback per procedure without indefinite global exceptions | Ticket, policy revision, retest |

### 13.1. Realistic acceptance criteria

Never set a naive “0 disconnects” threshold because legitimate roaming, reboots, and RF glitches still occur. A sound criteria set:

- **All managed clients in CORP scope show PMF negotiated** when policy mandates it, verified from session state.
- Clients failing required **are rejected with clear reasons**, never sneaking in under a weaker mode on the same policy.
- **Association success, roaming latency, and application availability** stay within operations-approved thresholds.
- Management-frame alerts capture **SSID/BSSID/channel/timestamp** plus matching AP/client logs, without treating one alert as a confirmed successful attack.
- Legacy exceptions document **owner, scope, compensating controls, and review date**.

If an AP/WLC hides negotiated PMF flags, find an **equivalent vendor-supported verification method** such as session diagnostics or RSN traces—never infer “protected” solely from a UI configuration checkbox.

## 14. Common mistakes

1. **“PMF encrypts all management frames.”** Baseline PMF protects **robust management frames**, not all beacons, probes, or initial exchanges.
2. **“WPA2-AES guarantees PMF is active.”** Data-frame encryption and PMF negotiation are independent attributes.
3. **“Enabling PMF capable protects every client.”** Optional admits non-PMF clients if the profile allows; check each session.
4. **“WPA3/WPA2 transition ensures every machine uses WPA3.”** Clients may fall back to WPA2 under transition conditions; check actual security mode.
5. **“PMF prevents all deauth DoS and RF jamming.”** PMF curbs spoofing of certain robust frames, yet cannot fix RF interference or hardware bugs.
6. **“PMF detects every rogue AP/evil twin.”** Network authentication, EAP server validation, SSID profiles, and WIDS/WIPS remain vital.
7. **“Source MAC matching BSSID proves the real AP sent the deauth.”** Frame MACs can be spoofed; inspect cryptographic protection and context.
8. **“If the AP supports PMF, clients surely support it.”** Capability depends on model, OS, driver, firmware, and profile.
9. **“A client failing to join a required SSID is under attack.”** It could simply be PMF/cipher incompatibility.
10. **“Ethernet captures are enough to inspect deauth frames.”** You need an 802.11 vantage point, typically monitor mode or an RF sensor.
11. **“BSSIDs showing the same SSID share the same security level.”** AP WLAN profiles/firmware can differ; verify by BSSID and session.
12. **“Turning off PMF fixes all roaming bugs.”** Many issues stem from RF, 802.1X, FT, DHCP, or controllers; weakening security introduces bigger risks.
13. **“BIP keeps all broadcast management payloads confidential.”** BIP focuses on integrity/authenticity/replay for eligible group frames, not encrypting content by default.
14. **“EAP auth success means full evil twin immunity.”** You must verify the EAP server certificate and trust policy; PMF alone does not authenticate spoofed networks.
15. **“Without deauth frames, Wi-Fi cannot drop.”** AP reboots, RF interference, timeouts, and software bugs still break links.
16. **“Guest SSID with PMF can skip client isolation.”** PMF does not replace segmentation and access controls behind the AP.

## 15. Applied exercises and hints

### Exercise 1 — Choosing PMF mode

A CORP network has 98% PMF-capable clients and 2% legacy barcode scanners. Operations proposes switching **all of CORP to PMF optional** so the scanners stay online. Which approach preserves a stronger posture?

**Hint:** verify the scanners cannot update firmware; consider a **separate SSID/VLAN with least privilege and a hardware replacement plan**, keeping PMF required on CORP for compatible clients. If an exception must be made, document owner, expiry, and tests rather than accepting permanent optional mode unassessed.

### Exercise 2 — Reading RSN capabilities

An AP advertises **MFPC=1, MFPR=1**. Client A has **MFPC=1** and Client B lacks PMF support. Assuming other auth/cipher conditions align, what are the expected association outcomes?

**Hint:** the AP is PMF-capable and requires it; A satisfies the requirement, whereas B cannot successfully join the required policy. Actual results still depend on inspecting logs and full authentication.

### Exercise 3 — Deauthentication alerts without connection loss

Wireless IDS receives many unprotected deauth frames while the WLC confirms Client A **negotiated PMF** and continues passing data. Should SOC report “confirmed successful exploitation”?

**Hint:** no. Suspicious management traffic exists; within the observed data, Client A did not drop due to these frames. Correlate captures, BSSID, timestamps, RF, session logs, and impact on non-PMF clients before concluding.

### Exercise 4 — Laptops lose Wi-Fi after controller update

After enabling required, some laptops fail to join the SSID while newer machines connect fine. List at least five pieces of data to gather before rolling back.

**Hint:** model/driver/OS, SSID/BSSID/AP, WPA cipher and RSN MFPC/MFPR, association/status reasons, WLC policy revision, 802.1X/SAE logs, behavior on other APs, roaming effects, and firmware versions. Confirm the failure is PMF rather than DHCP/DNS if association actually succeeded.

### Exercise 5 — PMF and evil twins

An adversary broadcasts an SSID identical to CORP. Are PMF-capable devices completely safe from the fake AP?

**Hint:** no. PMF does not authenticate initial beacons or full AP identity. You still need proper WPA modes, EAP/RADIUS certificate validation on Enterprise clients, managed profiles, and rogue AP monitoring to prevent downgrades onto weaker modes.

### Exercise 6 — Mapping threat → control → evidence

For a network with **CORP, GUEST, IoT** across APs on two controllers, determine:

- Which SSIDs can enforce **PMF required** immediately, and which need legacy evaluation?
- Which risks does PMF solve, and which require **802.1X/NAC, VLANs, firewalls, DNS protection, WIDS/WIPS**?
- Which logs and captures prove **PMF negotiated** and whether suspect frames **did/did not** break sessions?
- How can **roaming** be tested without injecting unauthorized management frames into production?
- When a client is incompatible, what exception process establishes clear owner, scope, and expiry?

**Hint:** compare device/SSID inventories, RSN configs, and session logs, then test on a staging WLAN. Evaluate both **protection level and application usability** after policy edits.

## 16. Quick checklist for WLAN architects and operators

| Question to answer | Expected evidence |
| --- | --- |
| Have AP and client PMF capabilities been inventoried? | Model, OS/driver/firmware inventory and pilot results |
| Is each SSID's PMF policy disabled, optional, or required? | Active WLAN profile/revision |
| Does the AP advertise accurate RSN MFPC/MFPR? | RSN IE from authorized trace/diagnostic |
| Do clients actually negotiate PMF? | AP/WLC per-client session security state |
| Does WPA2/WPA3 transition weaken policy? | Per-client negotiated security mode and PMF |
| Are legacy exceptions present and tightly isolated? | SSID/VLAN/role, firewall rules, owner, and review date |
| Are deauth/disassoc events trustworthy? | Protected status, session context, AP/client logs, and timeline |
| Are roaming/802.1X/RF issues tracked independently? | RADIUS logs, roam timers, RSSI/SNR/channel metrics |
| Is there evil twin defense beyond PMF? | Certificate policy, managed profiles, WIDS/WIPS rogue monitoring |
| Did policy changes break DHCP/DNS/APIs? | Post-association connectivity tests and flow/DNS logs |
| Is there a rollback plan that avoids disabling global security? | Change plan, pilot scope, separate exception SSID |

## 17. Summary

**Management Frame Protection (PMF)** is a vital shield for 802.11 **robust management frames**, especially when adversaries forge **deauthentication or disassociation** frames to disrupt protected Wi-Fi sessions. PMF applies session-aligned cryptographic protection supporting **integrity and anti-replay verification**, using components like **BIP/IGTK and SA Query** under standardized conditions.

In deployment, distinguish **PMF-capable APs**, **PMF-required SSIDs**, and **clients that actually negotiated PMF**. WPA3 and modern enterprise WLANs raise the baseline, yet **optional/transition modes**, legacy IoT, roaming, and AP/controller discrepancies can create gaps. Nor does PMF replace RF interference mitigation, evil-twin authentication, DHCP/DNS safeguards, segmentation, or firewalls.

A secure **SECURITY_NETWORK_SECURITY** design positions PMF squarely at the **wireless edge**, paired with **NAC/802.1X, appropriate WPA3 or WPA2-Enterprise, verified EAP certificates, segmentation, WIDS/WIPS, VPN/ZTNA where needed, and end-to-end monitoring**. Declare the control effective only after **reading per-client negotiation outcomes, validating eligible robust frames, correlating RF/session evidence, and confirming legitimate business traffic continues flowing**.
