# Site survey and signal leakage: Wi-Fi coverage surveying linked with network security

An office enjoys strong Wi-Fi at every desk, yet the employee network's signal can also be picked up in the public lobby, parking lot, or outside glass windows. Has data leaked? **Not necessarily.** Radio waves crossing physical boundaries are normal RF propagation; **signal leakage** does not mean an outsider decrypted traffic, authenticated, or accessed internal resources. However, unmanaged coverage can expand where adversaries can observe Wi-Fi frames, attempt connections, cause interference, or probe weak configurations.

A **site survey** is a physical and/or simulated study to understand wireless coverage, signal quality, interference, roaming performance, and capacity. In a security context, the survey must simultaneously answer two questions: **do legitimate users have solid connectivity where they need it?** and **where, on which channels, and to which unexpected devices is the network broadcasting?**

Within the **SECURITY_NETWORK_SECURITY** module, site surveys bridge Wi-Fi design with network segmentation, firewalls, NAC/802.1X, IDS/IPS, connection authentication, DNS, VPNs, and cloud architecture. This lesson emphasizes **authorized surveying, RF data interpretation, defense in depth, and post-deployment monitoring**, rather than assuming a single signal-strength metric proves security.

> **Principle:** Coverage optimization does not replace encryption, authentication, and authorization. No practical Wi-Fi design guarantees radio waves stop cleanly at walls, doors, or property lines. Survey only where authorized, and never transmit interference, spoof APs, or forcibly disconnect devices.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **coverage, capacity, roaming, interference, signal leakage**, and unauthorized network access risk.
2. Explain **RSSI/dBm, SNR, noise floor, channel utilization, retries, packet loss, and throughput** along with measurement limits.
3. Compare **predictive surveys, passive surveys, active surveys, and spectrum analysis**, selecting the right method for each task.
4. Design indoor and **authorized exterior-perimeter** surveys, including measurement maps, test gear, pass criteria, and evidence handling.
5. Analyze how **AP placement, antennas, transmit power, channels, channel width, building materials, and client uplinks** affect coverage and leakage.
6. Link RF findings with **WPA2/WPA3-Enterprise, 802.1X, PMF, NAC, VLAN/VRF, firewalls, and WIDS/WIPS**.
7. Investigate cases where a corporate SSID appears out-of-bounds, rogue APs appear, power configs drift, or building layouts change.
8. Build a verifiable **test matrix, survey report, and monitoring/re-survey schedule**.

## 2. Which problems does a site survey solve?

Never equate “a device sees the SSID” with “the network is ready and secure.” Wi-Fi may advertise an SSID yet lack call quality, fail to issue IPs, fail 802.1X authentication, or fail to reach DNS/gateways per policy.

| Dimension | Survey question | Consequence if overlooked |
|---|---|---|
| **Coverage** | At needed work locations, do devices get adequate signal? | Dead spots, unstable connectivity |
| **Capacity** | Can concurrent clients and traffic load be served? | Airtime saturation, rising latency and retries |
| **Roaming** | While moving between APs, do apps sustain quality? | Dropped voice/video calls or transactions |
| **Interference** | Is there co/adjacent-channel or non-Wi-Fi noise? | Reduced usable throughput and packet loss |
| **Signal leakage** | Where outside target areas can AP signals still be heard? | Larger RF exposure perimeter than expected |
| **Security posture** | Do APs, SSIDs, encryption modes, and zones match design? | Rogue APs, weak configs, broken segmentation |
| **Operational observability** | Can you tell which AP served a client at a given time? | Hard to trace incidents or spot anomalous changes |

A **coverage survey** is a set of radio measurements. A **Wi-Fi security assessment** must also verify authentication, access permissions, network paths, AP management, and applications. Both complement each other without substituting for one another.

### Distinguishing signal leakage from data leakage

| Term | What is observed | What can be concluded? |
|---|---|---|
| **RF/signal leakage** | An AP's SSID/BSSID or RF energy is received outside the intended service area | Signal reaches that area; **does not prove** outsiders entered the network |
| **Information disclosure via Wi-Fi management** | E.g., advertised SSID names, protection modes, or frame metadata | Can expose environment/config clues |
| **Unauthorized association** | An unauthorized device completes link association with an AP | Still requires checking auth results, VLAN, and network privileges |
| **Unauthorized access** | An unauthorized device or account accesses resources | Access-control incident; needs NAC/firewall/app evidence |
| **Data exfiltration** | Unauthorized data is genuinely transferred outside | Requires payload/path/asset/context evidence—never infer from RSSI alone |

**Wi-Fi is a shared radio medium.** Defense should never rely on hoping signals never cross a wall; ensure unauthorized devices/accounts **cannot authenticate or access resources** even when they receive the signal.

## 3. Essential RF concepts before surveying

### 3.1. 2.4 GHz, 5 GHz, and 6 GHz bands

| Band | Common traits | Survey implications |
|---|---|---|
| **2.4 GHz** | Ubiquitous; often penetrates certain obstacles farther than higher frequencies; few non-overlapping channels | Can travel farther outside buildings; prone to heavy noise/congestion |
| **5 GHz** | More channel choices within regulatory limits; supports higher throughput | Carefully survey walls/glass, channel utilization, and DFS where applicable |
| **6 GHz** | Supports modern Wi-Fi deployments on eligible devices/countries | Verify client compatibility, power/AP classes, local rules, and material attenuation |

Propagation depends on more than frequency: **wall materials, metallic-coated glass, ceilings, utility shafts, antenna orientation, reflections, power, noise, and client hardware** all matter. Never assume higher bands automatically “never leak outside.”

**Rules on channels, EIRP power, DFS, and indoor/outdoor operation vary by country and device class.** Some 6 GHz bands/modes also involve spectrum coordination controls. Never copy channel and power templates blindly from another country's documentation without checking local regulations.

### 3.2. RSSI and dBm

**Received Signal Strength Indicator (RSSI)** is an estimate of received signal strength reported by a measuring device. Many survey tools express received power in **dBm** (logarithmic power units).

Examples:

~~~text
-50 dBm : Stronger received signal
-67 dBm : Weaker signal than -50 dBm
-80 dBm : Weaker signal than -67 dBm
~~~

With negative numbers, **-50 dBm is stronger than -70 dBm**. However, RSSI is not an identical calibrated metric across all chipsets/drivers, and **strong signal never guarantees good quality** amid interference, contention, misconfiguration, or backend congestion.

### 3.3. Noise floor and SNR

**Noise floor** is the background energy level observed by the receiver in that band/channel as measured by the tool. **Signal-to-Noise Ratio (SNR)** is the difference between desired signal and noise, typically in **dB**.

~~~text
Illustrative example, same measurement point:

Signal level: -62 dBm
Noise floor:  -92 dBm
Approximate SNR: 30 dB
~~~

Subtracting dBm values illustrates the **power-level delta** under compatible measurement conditions. Tool-reported SNR varies by methodology and does not fully capture co-channel contention from other Wi-Fi transmitters.

### 3.4. Airtime, utilization, and retries

- **Channel utilization:** fraction of time a channel is busy per device measurement; distinguish Wi-Fi traffic from non-Wi-Fi energy.
- **Airtime:** shared transmission time on the radio medium; slow/distant clients consume far more airtime for the same bytes.
- **Retry/retransmission:** frames needing re-transmission, rising due to noise, collisions, client motion, or radio issues.
- **Data rate/MCS:** instantaneous PHY rate; **not application throughput**.
- **Packet loss, latency, jitter:** end-to-end outcomes critical for voice, video, and interactive apps.

**No single dBm or SNR threshold guarantees every app works well.** Define requirements first, then measure with representative real client hardware.

## 4. Four common survey types

### 4.1. Predictive survey: pre-deployment modeling

Designers load floor plans, wall materials, planned AP locations, antennas, bands, and power into RF planning software to **estimate coverage**.

**Pros:** fast comparison of options; essential for new builds before mounting gear.

**Limits:** blueprints often miss metallic window films, doors, shelving, furniture, occupancy, appliances, or external interference. **Simulations never replace post-install surveys.**

### 4.2. Passive survey: listening to beacons and the environment

A survey device listens for beacons/management frames and ambient signals within authorized areas to log **SSIDs, BSSIDs, channels, bands, RSSI, and AP density**; exact detail depends on adapter and tool.

**Pros:** low network impact and useful for seeing many APs, including non-organizational ones.

**Limits:** does not prove DHCP, DNS, 802.1X, throughput, or app functionality. Observed BSSIDs/SSIDs can also be spoofed; never assume ownership from SSID names.

### 4.3. Active survey: authorized test usage

The survey device **connects to an organization-owned, authorized SSID** and runs approved measurements like association/authentication, latency, loss, low-load throughput, and roaming.

**Pros:** reflects real client/app behavior.

**Limits:** results depend on adapter, driver, OS, software version, test server, and background load; one speed test does not represent every user. Cap test traffic to avoid disrupting production.

### 4.4. Spectrum analysis: observing RF energy

A capable spectrum analyzer detects **non-Wi-Fi activity** causing interference, such as other wireless gear, industrial emitters, or abnormal band energy. Standard Wi-Fi adapters **cannot fully replace dedicated spectrum analyzers**.

**Never transmit noise, jam, or induce outages to “test interference resilience.”** Spectrum analysis here means passive observation at authorized locations.

### Method selection table

| Objective | Suitable method | Key evidence |
|---|---|---|
| Plan AP placement pre-install | Predictive + blueprint check | Expected coverage/capacity model |
| Evaluate coverage and competing APs | Passive | Per-location RSSI/SSID/BSSID/channel |
| Prove apps work over Wi-Fi | Authorized Active | Latency/loss/throughput/roam/app success |
| Hunt non-Wi-Fi interference | Spectrum analysis | Time-series RF spectrum/occupancy |
| Check corporate signals leaving building | Authorized perimeter Passive | Per-point RSSI and verified AP identity |
| Verify Guest/Employee segmentation | Authorized Active network-security test | 802.1X/VLAN/IP/firewall/DNS/app logs |

## 5. Preparing a site survey: what must be agreed upon?

Before walking the floor, establish **scope, goals, approvers, and acceptance criteria**.

1. **Boundaries:** floors, workspaces, elevators, lobbies, public areas, parking lots, and exterior spots the team is **authorized to access**.
2. **Floor plans:** layouts, ceiling heights, walls, glass doors, metal partitions, elevators, warehouses, and large obstacles.
3. **Inventory:** AP ID, serial, location, switchport, controller/site, SSIDs, BSSIDs, bands, antennas, current power, and channels.
4. **Client types:** laptops, phones, warehouse scanners, IoT, 2.4/5/6 GHz support; BYOD/Guest policies.
5. **Business needs:** voice calls, video conferencing, barcode scanning, APIs, VPN access, real-time apps.
6. **Security goals:** areas where strong coverage is unwanted; SSIDs carrying sensitive access; Guest separation from internal.
7. **Measurement conditions:** peak vs. off-peak hours, occupancy, door states, racking, events, industrial machinery.
8. **Data sources:** survey adapters, controller/WLAN analytics, RADIUS/NAC, firewalls, authorized packet captures, and app logs.
9. **Data access rules:** never store passwords, private files, or user payloads just to measure signal.
10. **Recovery plan:** any post-survey AP/radio tuning needs an approved change, baseline, and rollback.

### Setting zone-by-zone acceptance criteria

For example, a company might set an illustrative target for voice/video areas of **RSSI around -67 dBm or better**, **SNR around 25 dB or higher**, and error-free roaming. These are **common illustrative design benchmarks**, not rigid mandates: hardware, PHY, band, density, and app tolerances determine actual thresholds.

In hallways/transitions, zero dropped calls during motion matters most. In metal-racked warehouses, measure at actual scanner height. Outside the perimeter, measure **signal level and access reachability from a security perspective**—never demand “RSSI equals 0.”

## 6. Designing survey routes and test points

Good surveys avoid arbitrary spot-checks right under APs. Use **pre-defined walk paths, clear coordinates or reference points, and consistent device height and orientation**.

~~~text
                OFFICE BUILDING (illustrative layout)

          +--------------------------------------+
          | Meeting Room   Hallway     Warehouse |
          |     P1          P2            P3     |
          |    [AP-A]                     [AP-B] |
          |                                      |
          |  Staff Area          Glass Lobby     |
          |    P4      P5            P6          |
          +--------------------+-----------------+
                               |
                        Exit / public walkway
                               |
                        P7: just outside
                               |
                        P8: authorized parking lot

   P1–P6: indoor coverage/capacity points
   P7–P8: signal leakage checks along authorized perimeter
~~~

### What to record at each point?

| Group | Fields to save |
|---|---|
| Location | Site, floor, zone, point ID, relative coordinates, device height, indoor/outdoor |
| Time | Timestamp, timezone, peak/off-peak, usage conditions |
| Measuring device | Model, OS, adapter/driver, tool version, antenna height/orientation |
| RF | Band, channel, channel width, RSSI, noise/SNR if supported |
| AP | SSID, BSSID, verified AP ID, radio band, policy/zone |
| Quality | Retries, utilization, latency, loss, throughput, or app success if measured |
| Security | Advertised protection type, unrecognized BSSIDs, lookalike corporate SSIDs, out-of-bounds areas |
| Assessment | Confidence, delta vs. baseline, reviewer, recommendations |

**Different devices or runs can yield different RSSIs at the same spot.** To compare before/after power edits, hold test hardware and posture constant and note variance sources.

### Common field survey mistakes

- Measuring only when the office is empty and doors stand open, missing peak occupancy.
- Holding the device against your body or rotating antennas randomly without notes.
- Using a high-gain laptop to represent smartphones or handheld scanners.
- Measuring only the associated AP's RSSI while ignoring competing APs and noise.
- Failing to verify that legitimate clients actually get **IP, DNS, default route, and access permissions** post-association.
- Misplotting coordinates on floor plans, producing misleading heatmaps and bad AP moves.

## 7. Signal leakage: measuring the phenomenon and boundaries accurately

**Signal leakage** in Wi-Fi refers to AP RF energy/frames being receivable in areas **outside the intended service footprint**. It happens through windows, doors, thin walls, hallways, roofs, parking lots, or open atriums.

### Common causes

1. APs mounted unnecessarily close to windows, glass walls, or exits.
2. Omnidirectional antennas radiating energy toward non-user areas.
3. Transmit power set too high for AP density, pushing cells outside.
4. Walls/doors attenuating less than predictive models assumed.
5. Directional antennas aimed at the wrong angle or mounted differently from design.
6. New APs appearing or auto-RRM adjusting channels/power over time.
7. 2.4 GHz carrying farther than expected in certain layouts and conditions.
8. Uninventoried APs or repeaters re-broadcasting SSIDs/cells outside planned areas.

**Never conclude “leakage equals an attack.”** Someone standing in a public street can see dozens of organizations' network names; that is basic RF physics. Evaluate risk by **signal strength, reach, SSID type, auth method, AP identity, and backend access paths**.

### Observation perimeter vs. enforcement perimeter

~~~text
               INSIDE BUILDING               OUTSIDE

    [Corporate AP] ------ RF signal -----> [Point P7]
           |                                Sees SSID/RSSI
           |                                     |
           |                              Unauthenticated
           v                                     |
  [802.1X / RADIUS] <---- only if client is authorized to join ----
           |
     [Policy / VLAN]
           |
     [Firewall / NAC]
           |
    [IAM-protected Apps]

  Hearing signal ≠ holding network keys ≠ entering VLAN ≠ accessing apps.
~~~

Signal leakage marks **RF exposure reach**, not proof that backend protections failed.

## 8. Thoughtful measures to reduce signal leakage

### 8.1. AP placement and antenna patterns

- Place APs to **serve occupied areas**, avoiding aiming primary antenna lobes straight out glass walls or into parking lots unnecessarily.
- Use **directional antennas** in hallways, warehouses, or perimeter edges where supported for that hardware.
- Verify **antenna gain, mounting orientation, obstructions, and EIRP regulations**; never boost gain illegally.
- Re-measure **interior target zones** before tuning; cutting leakage by creating indoor dead zones is a poor trade.

### 8.2. Transmit power and cell size

Lowering transmit power shrinks how far AP signals carry, however:

- **Wi-Fi is bidirectional.** A shouting AP cannot help a low-power client transmit back cleanly.
- Excessive power cuts cause **coverage holes, erratic roaming, and retries**.
- Automatic Radio Resource Management (RRM) can alter power later; monitor both policy and active levels.
- Overly tiny cells can trigger rapid roaming bursts and drive up infrastructure costs.

**Proper design tests both downlink AP → client and uplink client → AP**, monitoring SNR, retries, and real applications.

### 8.3. Channels, channel width, and co-channel interference

Wider channels raise PHY rates in clean spectrum, yet consume more spectrum and worsen contention in dense AP environments. In high-density areas, narrower channels within regulations often improve shared capacity.

- **Co-channel interference/contention:** multiple networks sharing a channel compete for airtime; not every slowdown is malicious interference.
- **Adjacent-channel interference:** overlapping nearby channels degrade reception; pay close attention in 2.4 GHz planning.
- **DFS/radar response:** on DFS channels, APs must vacate/shift if regulatory radar signals appear.
- **Channel plans:** account for both internal APs and neighbors; a clean paper plan may fail at peak hours.

Channel and power are **constrained optimization variables**, not “lowest is safest” or “max is best.”

### 8.4. Never use unauthorized active interference

**Never use jammers, mass deauthentication floods, spoofed APs, or neighbor interference** to test or “stop” leakage. Such actions disrupt users, harm third parties, and violate regulations. Authorized surveys measure RF and verify policy—they never attack Wi-Fi users.

## 9. Encryption and authentication matter more than “hiding signals”

Even with tuned power and placement, Wi-Fi waves still exit buildings. Design access controls **assuming outsiders can capture management frames and see network names**.

### Comparing protection mechanisms

| Mechanism | Role | Do not confuse with |
|---|---|---|
| **WPA2-Enterprise / WPA3-Enterprise** | Authenticates networks via 802.1X/EAP in proper designs, supporting identity policies | Needs proper EAP method and server validation; not just toggling “Enterprise” |
| **802.1X / RADIUS** | Authenticates and applies access policies for devices/users | Does not replace app authorization; policies rely on IAM/NAC |
| **EAP-TLS** | Uses certificates for authentication per deployment policy | Still requires PKI governance, issuance/revocation, and trust anchors |
| **Protected Management Frames (PMF, 802.11w)** | Protects standard-eligible robust management frames after security setup | Does not hide beacons/SSIDs or stop all RF jamming |
| **WPA-Personal / PSK or SAE** | Fits small/guest/device networks as needed | Broad secret sharing hinders per-user revocation; evaluate WPA3 support |
| **OWE / Enhanced Open** | Link encryption without Enterprise identity auth | Does not prove org AP ownership or grant private resource access |
| **Hidden SSID** | Suppresses broadcast name in some UI lists | Not strong security; names remain discoverable in exchanges |
| **MAC allowlists** | Assists certain operational workflows | MACs can be spoofed; not a secure identity |

For enterprise networks carrying sensitive data, **WPA2/WPA3-Enterprise paired with well-configured EAP and validation**, certificate/identity lifecycle management, and segmentation form the foundation. Test client capabilities (especially IoT/legacy) rather than dropping the entire system to weak modes just to make one legacy group connect.

### Keep sensitive info out of SSID names

SSIDs are generally observable over the air. Never embed **secret project names, passwords, org charts, or sensitive server names** into SSIDs expecting outsiders won't see them. Renaming or hiding SSIDs never substitutes for 802.1X, WPA, and authorization.

## 10. Rogue APs, Evil Twins, and unmanaged devices

A **Rogue AP** is an access point unauthorized under organizational policy. It may be:

- A personal router plugged improperly into the internal wired network.
- A staff-enabled hotspot for convenience.
- A legitimately mounted AP not yet logged in inventory.
- A device spoofing the enterprise SSID or appearance (**Evil Twin**) to lure clients.

An AP showing the **same SSID** or a similar BSSID to a corporate AP **does not prove** it belongs to management: SSIDs/BSSIDs can be spoofed. Conversely, an unfamiliar SSID near the building may belong to a legitimate neighbor rather than an internal rogue AP.

### Safe investigation steps

1. Compare SSID/BSSID and radio details against **WLAN controller inventory**.
2. Determine whether the AP actually **plugs into internal wired infrastructure** or merely broadcasts nearby.
3. Check switch MAC/port, NAC/RADIUS, controller configs, and change tickets.
4. Check EAP/server certificate validation on managed clients; stop clients from blindly trusting an AP just by matching SSID.
5. Task owners with verifying location and business purpose.
6. If credential phishing is suspected, follow security-incident procedures, assist users, and rotate/revoke certificates/accounts if needed.

**Never fire deauths, jam, or take down an unknown AP** merely because it appears in a scan list. Handling externally owned hardware must follow legal processes and owner outreach.

### How do WIDS and WIPS help?

**Wireless IDS (WIDS)** analyzes RF/WLAN events to raise alerts on unknown APs, changed security configs, or anomalous associations. **Wireless IPS (WIPS)** may offer active containment where authorized. However, active radio blocking requires **legal, compatibility, and disruption-risk review**, never default activation against every unfamiliar SSID.

## 11. Wi-Fi network segmentation and NAC

Completing radio association should never automatically grant full LAN access. Separate **Employee, Guest, BYOD, IoT, and Management** via VLAN/VRF, role-based ACLs, firewalls, or microsegmentation.

~~~text
                 [Managed Access Points]
                          |
                  [WLAN Controller]
                          |
                  [802.1X / NAC / RADIUS]
                          |
             +------------+-------------+
             |            |             |
          Employee       Guest          IoT
             |            |             |
        [Corp VLAN]   [Guest Zone]   [IoT Zone]
             |            |             |
        [Firewall / Identity-aware policy]
             |
          App / DNS / VPN / Cloud
~~~

### Reference access matrix

| Client/SSID | Admission method | Permitted destinations | Destinations to block |
|---|---|---|---|
| **Employee** | 802.1X, compliant device/account | Internal APIs and role-approved services | Direct DBs, out-of-scope management |
| **Guest** | Approved guest admission model | Internet and public services per policy | Internal subnets, NAC/RADIUS admin, DBs |
| **BYOD** | Onboarding or restricted privilege | Published apps, typically via VPN/gateway | Lateral access to internal assets |
| **IoT** | Device identity/specific rules | Brokers/controllers/device-mgmt services only | Unrelated Employee/Guest/DB |
| **AP Management** | Admin account/cert, MFA per platform | Controllers, monitoring, update services | Direct reachability from Guest or untrusted clients |

**Captive portals do not replace Wi-Fi encryption, strong auth, or firewalls.** They can serve visitor onboarding/terms as designed, yet network access must still be enforced at gateways/ACLs/segmentation. A client holding an IPv4/IPv6 lease via DHCP/SLAAC can still be blocked by the firewall from out-of-scope resources.

## 12. IPv4, IPv6, DHCP, DNS, and post-join paths

Site surveys focus heavily on radio, yet “Wi-Fi connects with no Internet” often starts at Layer 3 and above.

| Symptom | Likely causes | What to check |
|---|---|---|
| Sees SSID yet fails to join | 802.1X/EAP, PSK/SAE, radio mismatch, client profile | NAC/RADIUS, AP association logs, client events |
| Joins yet gets no IP | DHCP relay/scope, DHCPv6/RA, VLAN mapping, firewall | IP leases, VLAN/role, RAs, DHCP logs |
| Has IP yet fails DNS | DNS resolver policy, captive portal, dead DNS server | Resolver, gateway, and query logs |
| Has DNS yet fails apps | Firewall, TLS, routes, proxy/VPN, app IAM | Flow logs, routes, cert/app logs |
| Apps fail only while moving | Roaming, AP handoff, 802.1X reauth, IP mobility | Association timeline, client roam events, jitter |
| IPv4 works yet IPv6 fails | RAs, IPv6 firewall, default route, DNS AAAA, VPN | Dual-stack testing and IPv6 logs |
| High latency in one zone only | RF interference, airtime, AP backhaul, or backend | SNR/retries, channel utilization, wired uplink |

**Wireless signal leakage does not prove L3 reachability.** Even when testing from outside if authorized, you must still evaluate 802.1X/NAC, VLANs, IPv4/IPv6, DNS, and firewalls to assess true reachability.

### Wi-Fi roaming and helper mechanisms

Features like **802.11k/v/r** assist neighbor discovery, AP steering, or faster key transitions depending on hardware and config. They **do not guarantee** smooth roaming for every client. Test with real apps, active auth configs, network policies, and representative client gear.

## 13. Sample survey design for an office floor

**Hypothetical scenario:** An enterprise deploys two APs covering workspaces, a meeting room, and a hallway. The meeting room runs video calls, the warehouse runs handheld scanners, and the lobby features glass facing a public walkway. Security wants strong indoor quality while limiting strong employee-network leakage outside.

### Zones and objectives

| Zone | Requirement | Metrics to observe |
|---|---|---|
| P1 – Meeting room | Video calls, crowded meetings | Adequate SNR/RSSI, p95 latency/jitter, and acceptable retries |
| P2 – Hallway | Roaming in motion | Zero unexpected session drops across AP handoffs |
| P3 – Warehouse | Mobile scanners, metal racks | Coverage measured at exact device height and orientation |
| P4/P5 – Offices | Laptops, phones, VPN, and APIs | Stable connectivity under peak client density |
| P6 – Glass lobby | Perimeter edge | Usable inside lobby without blasting excess energy outward |
| P7 – Public walkway | Outside Employee service zone | Log received signal; never try joining without authorization |
| P8 – Parking lot | Authorized RF boundary audit | Assess leakage and verify AP identity; collect no personal data |

### Sample measurement data

**The table below is completely synthetic**, using one consistent test device to show how to interpret readings:

| Point | Nearest AP RSSI | Noise floor | Approx. SNR | Context | Preliminary assessment |
|---|---:|---:|---:|---|---|
| P1 | -55 dBm | -92 dBm | 37 dB | Meeting room | RF looks favorable; active test still needed |
| P2 | -67 dBm | -92 dBm | 25 dB | Hallway | Meets sample target; roam test needed |
| P3 | -76 dBm | -92 dBm | 16 dB | Metal-racked warehouse | Prioritize deeper testing with actual scanner gear |
| P4 | -60 dBm | -92 dBm | 32 dB | Office desks | Promising; check peak-hour utilization |
| P6 | -51 dBm | -92 dBm | 41 dB | Glass-edge lobby | Very strong; inspect antenna aim near windows |
| P7 | -63 dBm | -92 dBm | 29 dB | Authorized exterior spot | Notable leakage; not a data breach |
| P8 | -81 dBm | -92 dBm | 11 dB | Authorized parking lot | Beacons still visible; re-measure and assess |

**Never declare “P1–P8 pass/fail security” solely from these RSSI numbers.** Factor in apps, devices, measurement angles, peak shifts, and auth/segmentation controls.

### Analyzing proposed tuning

Suppose RSSI at P6 and P7 is very strong while P3 is weak:

1. **Inspect floor plan and mounting:** is the lobby AP aiming energy straight out the glass? Are warehouse racks blocking P3?
2. **Check radio parameters:** bands, current transmit power, channels, channel widths, client uplinks, RRM.
3. **Consider shifting APs or antennas:** aim energy into target zones rather than blindly cranking power up/down everywhere.
4. **Propose tuned changes under lab/change control:** adjust only relevant APs with approval and rollback.
5. **Re-survey:** re-measure P1–P8 under matching conditions, adding active tests at P3 and P6.
6. **Verify permissions:** Employee still mandates 802.1X and right zone; Guest/IoT cannot reach unauthorized assets.
7. **Post-change watch:** watch for coverage holes, roaming issues, channel utilization, AP client counts, and RRM reverting power.

If changes only drop P7 RSSI while breaking P6 Wi-Fi or leaving P3 weak, the adjustment **fails to meet goals**. Successful tuning optimizes **service quality and RF exposure** together.

## 14. Inspecting anomalous APs and wireless networks

During a survey, a surveyor may observe:

~~~text
SSID: CORP-EMP
BSSID: aa:bb:cc:dd:ee:01
Band: 5 GHz
Security shown by scanner: WPA2/WPA3-Enterprise
RSSI at P7: -63 dBm
Inventory: AP-A (needs verification)

SSID: CORP-EMP
BSSID: aa:bb:cc:dd:ee:99
Band: 2.4 GHz
Security shown by scanner: Different from approved profile
RSSI at P7: -57 dBm
Inventory: Not found
~~~

These are **synthetic figures**. An unfamiliar BSSID or different protection mode triggers investigation, **not instant Evil Twin proof**. Recently swapped hardware, transition settings, or neighboring businesses can look similar.

### Verification workflow

1. Check WLAN controller, inventory, change tickets, and SSID policy.
2. Remember legitimate APs can advertise **multiple BSSIDs** per radio/SSID by design.
3. If wired internal attachment is suspected, inspect switchports/NAC and IP allocation events.
4. If an unmanaged external spoofed SSID is confirmed, update monitoring and reinforce **EAP server certificate validation** to users.
5. If weak security settings are found on an actually owned AP, schedule a controlled change with client testing.
6. Never declare “data lost” merely because an AP shares the same name.

**BSSIDs look like MAC addresses, yet are not unforgeable proof of ownership.** Tools reporting AP identity must cross-check controllers, certificates, device management, and corroborating signals.

## 15. Survey acceptance metrics and confidence levels

| Metric group | Proper measurement | Interpretation pitfalls |
|---|---|---|
| **Coverage compliance** | Percentage of target points meeting app/client goals | One device's RSSI does not represent all clients |
| **SNR/Noise** | SNR distribution by zone, band, and time | SNR misses co-channel Wi-Fi contention |
| **Airtime/channel utilization** | Peak-hour distribution per radio/channel | Overnight snapshots miss real load |
| **Packet retry / loss** | Radio retries and end-to-end packet loss | Retries vary by chipset, load, and capture tool |
| **Throughput goodput** | Actual app bytes received under controlled tests | PHY link speed is not throughput |
| **Roaming success** | Handoff rate without breaking chosen user journeys | Roaming depends on client algorithms and apps |
| **Outside signal observations** | Set of perimeter points hearing SSID/BSSID and RSSI | Never equate exterior beacons with data exfiltration |
| **AP inventory coverage** | Observed APs/BSSIDs matched against controller inventory | Must distinguish legitimate neighbors |
| **802.1X/authentication success** | Auth pass rate and join time for authorized clients | Strong RSSI does not prove RADIUS works |
| **Security zone enforcement** | Guest/IoT/Employee tests against access matrix | Holding an IP does not grant DB access |

**Acceptance thresholds** must be pre-defined by business need, device class, RF regulations, and security goals—never impose a universal “outdoor RSSI must stay below -X dBm” rule. Evaluate leakage primarily by **trends over time, before/after deltas, and perimeter exposure**, while verifying access controls.

### Reporting without overstating evidence

- **Observed:** “At P7, AP-A beacons were received around -63 dBm using test adapter X.”
- **Hypothesis:** “The AP near the glass wall may be radiating too strongly into the exterior walkway.”
- **Verified:** “After approved antenna repositioning with identical gear/conditions, P7 RSSI dropped while P6 and roaming still met targets.”
- **Not proven:** “No one outside can observe or access the network.”

**Security surveys must separate observations, hypotheses, verified facts, and unproven claims.**

## 16. Post-deployment tracking and re-survey triggers

RF environments never stay static. Renovations, furniture moves, neighboring tenants, new APs, or firmware updates can invalidate old heatmaps.

### Operational telemetry sources

- **WLAN controller/cloud management:** radio power/channel/width, AP health, SSID/BSSID inventory, client associations, roaming failures, retries.
- **NAC/RADIUS/802.1X:** auth attempts, EAP failures, certificate errors, role/VLAN assignments.
- **WIDS/WIPS:** unknown APs, security capability changes, or suspicious RF events per policy.
- **Firewall/DNS/DHCP/IPv6 RA:** inter-zone traffic, DNS resolvers, IP leases, client default routes.
- **Application/Synthetic testing:** login, video call, API, VPN quality, and user-reported tickets.
- **Change management:** AP moves, antenna swaps, firmware, controller configs, floor expansions, new IoT gear.

### Re-survey triggers

1. Adding or moving APs, changing antennas, or adjusting power.
2. Altering walls/glass, adding meeting rooms, warehouse racks, or heavy machinery.
3. Enabling a new band or modifying channel-width/DFS policy.
4. Rising staff density, shifting to video conferencing, or deploying scanners/IoT.
5. Spikes in client auth failures, roam failures, or abnormal retries.
6. WIDS spotting lookalike org APs/SSIDs or new beacons inside protected zones.
7. Post credential/Wi-Fi incidents, NAC edits, or Guest/Employee boundary shifts.
8. Scheduled reviews near glass lobbies, parking lots, and sensitive equipment rooms.

**Do not wait for user complaints to re-survey.** RF shifts can widen leakage or erode capacity long before causing blatant outages.

## 17. Handling excessive unintended signal leakage

### Phase 1 — Verify the signal

1. Confirm the test spot is **authorized to access**, logging timestamp and measuring hardware.
2. Record SSID, BSSID, channel, band, RSSI, and perimeter coordinates.
3. Match the BSSID against AP inventory/controller and active radio configs.
4. Check for multiple APs, repeaters, personal hotspots, or neighbors causing confusion.
5. Never call it a data breach without access-control bypass evidence.

### Phase 2 — Root-cause analysis

- AP and antenna location relative to glass/walls, mounting height, and aim.
- Radio transmit power, channel, band, channel width, and RRM state.
- Peak-hour occupancy, real wall materials, and building renovations.
- Signal/roaming/throughput at interior points needing service.
- WLAN security profile, EAP server validation, PMF, and post-connect segmentation.

### Phase 3 — Propose and execute changes

1. Try **moving APs/re-aiming antennas**, cell shaping, and per-AP power tuning.
2. Flag interior test points at risk of losing coverage and plan regression tests.
3. Approve changes, back up pre/post configs, and deploy in proper maintenance windows.
4. Avoid tweaking controller-wide radio policies just to fix one exterior test point without impact assessment.
5. Never disable 802.1X, drop PMF, or open the network just to patch a roaming or buggy-client issue.

### Phase 4 — Re-test and verify

- Re-measure identical indoor/perimeter spots and compare deltas.
- Test video calls, apps, roaming, throughput, and weak client hardware.
- Confirm Guest, Employee, BYOD, and IoT keep receiving exact zones/permissions.
- Watch WIDS, auth failures, client retries, and channel utilization.
- Mark **PASS/FAIL/INCONCLUSIVE**, updating heatmaps, inventory, and review schedules.

**If leakage cannot be lowered further without hurting indoor coverage, that is not automatically a security failure** once authentication, authorization, encryption, and monitoring meet approved risk tolerances. Document residual risk transparently.

## 18. Safe observation lab exercise

Lab goal: observe RF on controlled devices, record SSID/BSSID and signal strength at authorized survey points, and compare against real experience. **Never harvest passwords, capture user payloads, send deauthentications, or attempt logging into third-party networks.**

### On authorized Windows systems

~~~powershell
netsh wlan show interfaces
netsh wlan show networks mode=bssid
ipconfig /all
~~~

These read network/WLAN state; output and signal percentages or values vary by adapter/driver. Never assume Windows percentage signal maps linearly to dBm without calibration.

### On authorized Linux systems

~~~bash
nmcli device status
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list
ip route
ip -6 route
~~~

Commands assume **NetworkManager/nmcli**. Distributions and adapters vary in supported fields, and listings may show cached scan results depending on drivers—not precision substitutes for calibrated survey adapters.

To view the active Wi-Fi link if supported tools exist:

~~~bash
iw dev
iw dev wlan0 link
~~~

Substitute your actual interface name for **wlan0**. OS utilities offer useful visibility, though accuracy and granularity may not match dedicated calibrated survey gear.

### What to log on the lab worksheet

~~~text
Survey ID:          WLAN-RF-01
Date/timezone:      [measurement time and timezone]
Site/floor/point:   [authorized survey location]
Inside/perimeter:   [indoor / authorized exterior perimeter]
Device/adapter:     [model + OS + driver]
SSID/BSSID:         [checked against inventory or not]
Band/channel:       [observed values]
RSSI/SNR:           [values and measurement source]
Noise/utilization:  [values if tool supports]
Association:        [test ONLY on authorized SSID]
802.1X/role:        [authorized log outcome]
Client app result:  [if active test performed]
Security boundary:  [expected SSID/zone/firewall]
Observation:        [what was measured]
Hypothesis:         [possible causes]
Assessment:         [PASS / FAIL / INCONCLUSIVE]
Change/owner:       [ticket / reviewer]
~~~

Use **INCONCLUSIVE** when inventory is missing, AP ownership is unproven, tools fail to report trustworthy RSSI, or segmentation checks are incomplete. Never mark PASS solely because a device can see the SSID.

## 19. End-to-end acceptance testing from RF to network and apps

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **WLAN-01** | Employee in meeting room | Adequate RSSI/SNR, video calls/apps meet targets |
| **WLAN-02** | Scanner moving across warehouse | No dead spots breaking critical tasks |
| **WLAN-03** | Client walks P1 through P2 to P4 | Roaming preserves chosen user journeys |
| **WLAN-04** | Readings at authorized P7/P8 | Quantified leakage recorded; no inferred data breach |
| **WLAN-05** | Authorized client joins Employee SSID | 802.1X authenticates cleanly; right role/VLAN/policy applied |
| **WLAN-06** | Guest tries internal service in authorized lab | Denied by the proper security boundary |
| **WLAN-07** | Dual-stack/IPv6 client on Wi-Fi | Proper RA/DNS/routes and firewall policy |
| **WLAN-08** | Unrecognized BSSID/SSID spotted during survey | Triaged against inventory; never auto-tagged malicious |
| **WLAN-09** | Peak-hour stress test | Airtime/retries/latency stay within business SLAs |
| **WLAN-10** | Approved antenna/power tuning | Target leakage drops without unacceptable coverage/roam loss |
| **WLAN-11** | Authorized M2M/IoT API over Wi-Fi | Operates under device policy without wrong interactive auth prompts |
| **WLAN-12** | Client loses Wi-Fi while Ethernet/app remains healthy | Investigate the exact failing layer rather than blaming firewall/DNS |

**When testing Guest/Employee segmentation**, connect solely to authorized lab targets; never scan or attempt logging into out-of-scope systems to “verify” security.

## 20. Investigation scenario: company SSID heard in parking lot

**Hypothetical context:** An IT staff member standing in an authorized parking lot spots **CORP-EMP** with relatively strong signal. Simultaneously, SOC receives an alert for an uninventoried BSSID advertising a lookalike SSID. Some users also report flaky Wi-Fi near the glass lobby.

### Possible hypotheses

1. **Valid AP radiating too far:** glass-adjacent mounting or high power causing leakage.
2. **Valid AP missing inventory sync:** recent hardware swap or slow controller update.
3. **Unauthorized AP on internal network:** unapproved hardware plugged into a switch.
4. **Spoofed SSID/Evil Twin:** nearby device mimicking the company SSID; needs confirmation.
5. **Altered RF settings:** RRM, firmware, channel/antenna shifts, or new obstructions.
6. **Interference/co-channel contention:** lobby flakiness may be unrelated to leakage.

### Ordered analysis sequence

1. **Preserve observations:** location, time, adapter, SSID/BSSID, channel, RSSI.
2. **Check inventory:** see which APs the controller manages, radio security profiles, and recent changes.
3. **Inspect wired/network logs:** if an internal rogue AP is suspected, check switchports/NAC and attached devices; never tamper with external APs.
4. **Evaluate client security:** confirm EAP server certificate validation and onboarding rules; never encourage accepting arbitrary certs.
5. **Survey RF indoors and along perimeter:** compare coverage, interference, throughput, and roaming under consistent tooling/conditions.
6. **Pinpoint root cause:** AP power/placement, unmanaged hardware, radio performance, or other config drift.
7. **Apply approved remediation:** adjust antenna/power/placement or bring rogue hardware under proper governance with rollback.
8. **Verify end-to-end:** legitimate Wi-Fi works, 802.1X/VLAN/IPv6/firewalls hold, and signal leakage is re-measured.

**Valid preliminary finding:** “Signals from one or more devices advertising a corporate-like SSID are receivable in the parking lot; ownership and impact require verification.” **Insufficient grounds** to claim data eavesdropping, network intrusion, or stolen employee passwords.

## 21. Common misconceptions

| False claim | Why wrong or incomplete | Proper approach |
|---|---|---|
| “Seeing SSID outside walls means data leaked” | RF crossing boundaries proves neither access nor decryption | Verify auth, encryption, segmentation, and real events |
| “Hiding the SSID makes Wi-Fi invisible” | Hidden SSIDs are not strong security | 802.1X/WPA, client controls, and network permissions |
| “Strong RSSI means fast Wi-Fi” | Noise, airtime, retries, backhaul, and apps still govern speed | Measure SNR, utilization, loss, and real apps |
| “One meter gives absolute readings” | Adapters, orientation, drivers, and clients vary | Standardize method and test representative gear |
| “Min power on all APs is safest” | Creates coverage holes and breaks client uplinks | Tune by service zone and re-survey |
| “Maxing AP power fixes every dead spot” | Weak client uplinks and noise remain | Inspect antenna/placement/SNR bidirectionally |
| “BSSID matching inventory guarantees real AP” | BSSIDs can be spoofed | Correlate controller, switch, NAC, and EAP security |
| “Every unfamiliar SSID is an internal rogue” | Neighbors/guests may be legitimate | Verify ownership and wired attachment |
| “WIPS should auto-disconnect suspect APs” | Disrupts neighbors and risks legal trouble | Classify, approve, and act strictly within owned scope |
| “Captive portal secures Guest Wi-Fi” | Portals neither encrypt links nor stop lateral paths | Segmentation, firewalls, and session controls |
| “WPA3 eliminates the need for surveys” | Encryption doesn't fix coverage, roaming, or noise | Survey RF and test apps separately |
| “WPA Enterprise auto-verifies the right server” | Client/EAP may still skip server checks | PKI, managed profiles, and cert validation |
| “IPv4 policy protects IPv6 too” | Dual-stack can route separately | Inspect RAs, IPv6 routes, DNS, and ACLs |
| “One good heatmap lasts forever” | Buildings, load, APs, firmware, and neighbors evolve | Monitor and re-survey on triggers |
| “Missing beacons in one scan means zero leakage” | Packet loss, orientation, and tool limits miss frames | Repeat scans across points/conditions and note uncertainty |

## 22. Self-check questions

1. How does a **site survey** differ from a wireless **security assessment**?
2. Why does receiving corporate SSID beacons in the parking lot not prove **data exfiltration**?
3. Between **-55 dBm** and **-75 dBm** RSSI, which is stronger? Can throughput be concluded from that alone?
4. With **-60 dBm** signal and **-90 dBm** noise floor, roughly what is the SNR in dB? What caveats apply?
5. How do predictive, passive, active surveys, and spectrum analysis differ in strengths and limits?
6. Why can relying solely on RSSI as a KPI overlook **co-channel interference** and airtime congestion?
7. Which parameters should be measured indoors and at an exterior perimeter point for comparison?
8. What AP/antenna/power tweaks might reduce leakage yet degrade user experience?
9. Why must lowering AP power also verify **client uplinks**?
10. What do 802.1X/EAP, WPA3-Enterprise, and PMF protect? Does PMF hide beacons?
11. If two BSSIDs advertise the same SSID, is that enough to label one an Evil Twin?
12. How does WIDS differ from WIPS, and why does active radio blocking require special controls?
13. Why does Guest Wi-Fi still need segmentation and firewalls even with a captive portal?
14. A client has strong signal yet no IPv6 default route: what will a radio site survey help with and what will it miss?
15. Design a test proving reduced RSSI outside glass windows **without breaking video calls in the meeting room**.
16. In the case study, what evidence is needed before acting on an uninventoried SSID?
17. When should you re-survey: after AP firmware updates, glass wall renovations, adding IoT, or only during outages?
18. Why should reports separate **observed, hypothesis, verified, and not proven**?

## 23. Key takeaways

**Site surveys and signal leakage** mean understanding and controlling wireless coverage **according to usage needs and risk boundaries**. Surveys must match **predictive, passive, active, and spectrum analysis** to the right goals, measuring RSSI, SNR, noise, channel utilization, retries, roaming, and real apps consistently. Good coverage keeps authorized clients working where needed; leakage must be **logged at authorized boundaries** without jumping to data-loss conclusions.

**Signals exiting walls do not mean authentication was bypassed.** Core protections remain **WPA2/WPA3-Enterprise, 802.1X/EAP with proper server verification, suitable PMF, NAC, Guest/Employee/IoT segmentation, firewalls, and WIDS/EDR/controller monitoring**. Optimizing AP placement, antennas, channels, and power can curb unnecessary exterior bleed, yet must verify bidirectional RF, capacity, roaming, and actual user workflows. Every change needs **baselines, approval, before–after readings, access-matrix tests, and rollback**, while avoiding unauthorized RF interference or concluding incidents from a lone SSID/BSSID.
