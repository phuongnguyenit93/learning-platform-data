# Checking Band, Channel, Distance, and Obstacles

## Learning Objectives

In the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module, wireless failures often vary by location, time, device, and load. A machine can discover an SSID, associate successfully, and obtain an IP, yet still experience slow application access due to radio signal quality, channel interference, roaming, or path congestion behind the access point (AP). Conversely, a "strong" Wi-Fi icon does not prove DNS, routing, TCP, TLS, or HTTP are healthy.

This lesson focuses on **checking band, channel, distance, and obstacles through controlled measurements**. Learners collect connection metrics, measure data transfer across multiple locations, correlate AP and client logs, and isolate the root cause before changing channels, raising transmit power, or installing additional APs.

After this lesson, you can:

- Distinguish the practical characteristics of **2.4 GHz, 5 GHz, and 6 GHz** Wi-Fi, along with the prerequisites for clients to use each band.
- Read **SSID, BSSID, frequency/channel, channel width, RSSI, SNR, airtime usage, retries, and link rate**, understanding the limitations of each metric.
- Evaluate the effects of **distance, walls, metallic-coated glass, concrete floors, people, and obstacles** on radio quality.
- Recognize **co-channel contention, channel overlap, non-Wi-Fi interference, DFS**, and roaming without drawing conclusions from a single SSID scan.
- Execute a low-impact measurement workflow, preserve evidence, and verify a scoped change.

> **Core principle:** identify the exact **client – BSSID/AP – location – timestamp – band/channel** of a failure before altering configuration. Compare measurements under as similar conditions as possible, while separating Wi-Fi faults from DHCP, DNS, gateway, and application failures.

## 1. Seeing the Full Path from Device to Application

A typical Wi-Fi connection crosses multiple hops:

~~~text
Client device (laptop/phone)
       |
       |  Wi-Fi: 2.4 / 5 / 6 GHz
       |  RSSI, SNR, channel, retries, airtime, roaming
       v
Access Point (AP) / mesh node
       |
       |  Ethernet uplink or wireless mesh backhaul
       v
Switch / VLAN / firewall / gateway
       |
       |  IP routing, DNS, TCP, TLS, HTTP
       v
Target server or service
~~~

**Seeing an SSID** only proves the client observed broadcast frames or network information at scan time. **Successful association** indicates the client joined an 802.11 connection with the AP; it does not by itself prove successful authentication at every layer, receipt of a valid IP address, or service access. Some networks enforce 802.1X/EAP, captive portals, NAC policies, or pre-auth blocks before granting internal access.

A successful `ping gateway` only reflects the test to the gateway at that moment. An HTTP 200 from an Internet server traverses Wi-Fi, AP backhaul, and several other layers; if it is slow, further measurements are needed to identify **which hop** introduces delay.

### 1.1. Four Symptom Groups to Separate

| Reported symptom | Facts to collect immediately | Investigation direction |
| --- | --- | --- |
| "Cannot see Wi-Fi" | SSID, location, supported bands, radio status, channels/APs broadcasting, channel-change history | Scan/BSS visibility, coverage, regulatory rules, AP |
| "See SSID but cannot connect" | BSSID, association/authentication error codes, security mode, client/AP logs | 802.11 association, WPA2/WPA3, 802.1X, access policy |
| "Connected but very slow/unstable" | RSSI/SNR, retries, link rate, channel utilization, roaming, tests to gateway and service | Radio quality, interference, airtime, backhaul, IP |
| "Strong Wi-Fi but cannot browse" | IP/gateway/DNS, DHCP logs, gateway ping/comms, TCP/TLS/HTTP | LAN/upstream or application; insufficient basis to blame radio |

These groups can overlap. Record the **verbatim error message** on the client, UTC timestamp, OS/driver, SSID/BSSID, and the most recent time the connection worked.

## 2. Choosing the Right Band: 2.4 GHz, 5 GHz, and 6 GHz

Each band has distinct channel planning, attenuation, and compatibility characteristics. Modern networks often broadcast the same SSID across multiple bands; **the SSID does not uniquely identify the band**. Read the actual channel/frequency and BSSID to which the client connects.

| Characteristic | 2.4 GHz | 5 GHz | 6 GHz |
| --- | --- | --- | --- |
| Penetration/traversal through obstacles, all else equal | Typically more favorable in path loss | Typically higher attenuation than 2.4 GHz | Typically slightly higher attenuation than 5 GHz under equal conditions |
| Channel space | Limited, prone to overlap in dense AP areas | More channels, subject to region and DFS | Many wide channels where allowed, subject to national regulations |
| Device support | Very common, including legacy IoT | Common on modern laptops/phones | Requires compatible Wi-Fi 6E/7 hardware, OS, and AP |
| Common risks | Bluetooth, 2.4 GHz gear, co-channel/overlapping APs | DFS, roaming, and attenuation through multiple walls | Reduced range through obstacles, unsupported legacy gear, regulatory limits |
| Typical usage | Legacy/IoT devices and hard-to-cover locations | Devices needing performance and stability in well-covered areas | Compatible devices within adequately dense coverage zones |

A higher band **does not automatically mean faster**. Real speed also depends on the Wi-Fi standard, MIMO spatial streams, channel width, SNR, AP/client capabilities, device density, scheduler, interference, backhaul, and application load.

### 2.1. Prerequisites for a Client to Use 6 GHz

A device that "supports Wi-Fi 6" (802.11ax) **does not by default** support 6 GHz: Wi-Fi 6 can operate solely on 2.4/5 GHz. Verify whether the device has Wi-Fi 6E or Wi-Fi 7 with matching 6 GHz radio hardware, OS/driver support, AP configuration, and **spectrum regulations in the deployment country**.

6 GHz networks have different security requirements and deployment behaviors from many older 2.4/5 GHz setups; devices/SSIDs must support the configured security method, typically WPA3 or a compliant modern mechanism. If a machine does not see a 6 GHz BSSID, do not assume the AP is not transmitting before verifying these prerequisites.

### 2.2. Path Loss and Reasoning About Attenuation

In a **free-space** model, holding frequency and other factors constant, **doubling distance adds roughly 6 dB of attenuation**. This is a reference formula, **not** an exact rule in multi-wall offices where reflections, absorption, multipath, differing transmit powers, and beamforming apply.

At equal distance under ideal conditions, higher frequencies incur higher free-space path loss. However, do not use that loss figure to assert 5 GHz is always weaker than 2.4 GHz everywhere: the two radios may differ in transmit power, antennas, PHY technology, and AP density.

**Do not bulk-move devices from 5 GHz to 2.4 GHz just because one corner of a room has dead spots.** Pushing many clients onto an already crowded 2.4 GHz band can degrade overall performance even if RSSI numbers rise.

## 3. Wi-Fi Channels: Co-Channel, Overlap, and Channel Width

A channel defines the slice of spectrum used by a radio. Two APs on the same band may share a channel, use overlapping channels, or be separated enough to minimally affect each other. Evaluation must consider **band, center channel, channel width, coverage overlap, and airtime usage**.

### 3.1. 2.4 GHz Channels

In regions permitting channels 1–11 at 20 MHz width, a **1/6/11** layout is commonly used to limit overlap among neighboring cells. This is **not a universal global list**: licensed channels depend on country and hardware. Setups using other channels or 40 MHz at 2.4 GHz require separate interference and regulatory checks.

**Illustrative diagram** of three APs with overlapping coverage:

~~~text
AP-A: 2.4 GHz channel 1   AP-B: 2.4 GHz channel 6   AP-C: 2.4 GHz channel 11
          ~~~~~                   ~~~~~                      ~~~~~
         Coverage                Coverage                   Coverage

If AP-A and AP-B both transmit on channel 1 in overlapping coverage,
clients must share radio medium access time.
~~~

**Co-channel** is not inherently a misconfiguration: Wi-Fi devices normally share the medium via channel-access protocols. When many devices operate within hearing range, airtime is shared, reducing available throughput and increasing wait times. **Adjacent/overlapping-channel** signals can also cause interference where systems do not coordinate access cleanly, often worse in very dense environments.

Switching to a channel with fewer APs is **not guaranteed better** if that channel carries heavy airtime load, strong neighbor signals, or non-Wi-Fi interference. Survey at client locations across multiple times.

### 3.2. 20/40/80/160 MHz Widths and Beyond

Wider channels can support higher PHY rates **when SNR is sufficient, devices are compatible, and spectrum is clean**. In return, they consume more spectrum, leave fewer independent channels for planning, and raise the risk of interference or channel contention in dense AP areas.

- **2.4 GHz:** typically prefer **20 MHz** in multi-AP/multi-device environments to curb overlap.
- **5 GHz:** weigh 20/40/80/160 MHz against cell density, demand, and permitted spectrum. Never assume 80 MHz is always better than 40 MHz.
- **6 GHz:** wider channels can be deployed where hardware and regulations allow; still measure airtime, coverage, and compatibility. Wi-Fi 7 introduces its own mechanisms and channel widths on supported hardware.

**Link/PHY rate is not application throughput.** Control frames, retransmissions, medium contention, security/protocol overhead, and other stations sharing the channel keep usable throughput significantly lower.

### 3.3. DFS on Certain 5 GHz Channels

Some 5 GHz channels are governed by **Dynamic Frequency Selection (DFS)** rules to avoid interfering with radar systems. An AP may need to listen on a channel before transmitting or **switch channels upon detecting radar** per regulatory requirements. Clients may then see the SSID/BSSID vanish briefly, disconnect, or roam.

Signs to record:

- AP/controller logs showing DFS/radar events, channel availability checks, or channel shifts.
- Does the channel-change timestamp align with client disconnects?
- Which channels did the AP use before/after, do clients support them, and is the regulatory domain accurate?

**Never disable DFS or transmit on restricted channels to troubleshoot.** If a DFS hypothesis is supported, select permitted non-DFS/alternative channels and verify coverage and load under your organization's configuration workflow.

## 4. Meaningful Metrics: RSSI, SNR, Noise, and Airtime

### 4.1. RSSI and dBm

**RSSI** reflects received signal level as measured by hardware/driver. Tools may show received power in **dBm**, numeric RSSI, or OS-converted **signal quality percentage**. Never take a percentage and equate it to dBm across different devices.

With dBm, less negative numbers indicate stronger signals:

~~~text
-45 dBm is stronger than -65 dBm
-65 dBm is stronger than -80 dBm
~~~

dBm values are usually negative because received power is below 1 mW. However, what is "sufficient" varies by voice/video apps, channel width, PHY standard, noise floor, antennas, and environment.

The following table provides **trend-spotting guidelines**, not an SLA threshold for every network:

| Reference RSSI | Preliminary interpretation | What else to check |
| --- | --- | --- |
| Around −50 to −60 dBm | Usually quite strong in many environments | SNR, airtime, retries, uplink/AP backhaul |
| Around −65 to −70 dBm | May suit many workloads if SNR and load are good | Voice/video traffic, roaming, packet loss |
| Around −75 to −80 dBm | Watch for rate drops or instability risk | SNR, modulation/rate, retries, and position |
| Lower than around −80 dBm | May lack signal margin for many apps | Obstacles, client capability, closer alternative AP |

**Never optimize based on RSSI alone.** A client at −55 dBm can be slow if the channel is overcrowded; a client at −70 dBm can run smoothly if SNR is good and load is light.

### 4.2. SNR and Noise Floor

**Signal-to-Noise Ratio (SNR)** is expressed in dB. If compatible signal power and noise floor measurements exist on the same receiver/channel, you can approximate:

~~~text
SNR (dB) ≈ RSSI (dBm) − Noise floor (dBm)

Example A: RSSI −58 dBm; noise floor −92 dBm → SNR approx. 34 dB
Example B: RSSI −76 dBm; noise floor −89 dBm → SNR approx. 13 dB
~~~

Example A has a larger margin for decoding signals than B, though real speed still depends on fading, retransmissions, modulation/coding, time-varying interference, and load. **Driver/AP-reported noise floor can be imprecise or use differing measurement methods**, so do not compare absolute figures across non-equivalent devices.

Some tools do not report SNR or noise power. In those cases, lean on other metrics such as retry rates, fluctuating PHY rates, airtime/channel utilization, AP logs, bounded throughput, and packet loss.

### 4.3. Channel Utilization, Airtime, and Retries

| Metric | Question it answers | Limitations |
| --- | --- | --- |
| **Channel utilization / busy time** | What percentage of time does the radio sense the channel as busy? | May include external Wi-Fi, noise, or busy time; measurement varies by AP |
| **Per-client/SSID airtime** | Who is consuming the most TX/RX time on the channel? | Differs from byte count; low-rate clients can consume huge airtime |
| **Retries / retransmissions** | Are frames frequently needing retransmission? | Can be due to weak signal, contention, interference, hidden nodes, or drivers |
| **MCS/PHY rate** | What modulation, coding, and rate did the radio choose? | Not equal to TCP/HTTP throughput and can differ uplink vs downlink |
| **Disassociation/roaming logs** | When and why did clients leave an AP or switch BSSID? | AP sees only one side; client logs are needed for correlation |
| **Latency/loss to gateway** | How much delay/loss is on the path to the gateway? | Includes radio, AP, and gateway path; ICMP may be rate-limited |

Example: a meeting puts 50 clients on 2.4 GHz; each machine has strong RSSI, yet airtime load nears saturation. Symptoms are meeting-hour slowdowns. This suggests **shared-medium congestion**; it is not yet grounds to boost transmit power. Inspect client distribution per radio, retries, channel utilization, timing, and a controlled network test.

## 5. Distance and Obstacles: Survey Instead of Guessing

### 5.1. Obstacles That Commonly Affect Signals

| Real-world condition | Possible impact | How to verify |
| --- | --- | --- |
| Brick walls, multi-layer drywall | Attenuates, reflects, or alters propagation paths | Compare RSSI/SNR/retries on both sides of the wall on the same BSSID/channel |
| Reinforced concrete, multi-story slabs | Significant attenuation; heavy multipath reflection | Measure at actual usage spots rather than reading floor plans alone |
| Metallic-coated glass, fire doors, metal cabinets | Can strongly shield or reflect | Measure before/after the obstacle; do not guess from material color alone |
| Water, aquariums, human bodies, crowds | Can absorb/alter paths, especially under direct line-of-sight blocking | Compare empty vs crowded periods under matching load |
| Furniture, elevators, utility shafts | Creates RF shadows, reflections, and multipath | Survey multiple points at device usage height |
| Microwaves, 2.4 GHz gear, Bluetooth, industrial devices | Can create co-channel/adjacent-spectrum interference | Check busy time/impact by schedule; use a spectrum analyzer if authorized |

**Never assign a fixed dB loss number to every wall.** Even "concrete walls" vary widely depending on thickness, rebar, moisture, angle of incidence, and antenna placement.

Wi-Fi also experiences **multipath** and fading: shifting a device by tens of centimeters, rotating a laptop, closing a metal door, or changing room occupancy can alter readings. Always measure at **actual user working locations** and repeat a small controlled number of samples.

### 5.2. Point-by-Point Survey Method

Select at least three locations along real usage paths:

~~~text
AP -- V1: near AP, minimal obstacles
       |
       +-- V2: adjacent room, through one partition
       |
       +-- V3: distant work corner, through two walls and electrical gear
~~~

At each point record **relative coordinates/zone and operating height**, e.g., "V3, desk next to metal cabinet, 12 m line-of-sight from AP." Never rely on distance alone without accounting for walls, floors, and equipment.

Measurement template using the same client, SSID, and test method:

| Location | BSSID/channel | RSSI | SNR if available | Retries/airtime | Gateway ping | Service load |
| --- | --- | ---: | ---: | --- | --- | --- |
| V1 near AP | AP-A / ch 36 | −52 dBm | 33 dB | Low retries, channel idle | Stable | Stable |
| V2 behind one wall | AP-A / ch 36 | −67 dBm | 22 dB | Higher retries | Some jitter | Occasionally slow |
| V3 behind two walls | AP-A / ch 36 | −79 dBm | 11 dB | Retries spike | Packet loss | Frequent timeouts |

**Data is purely illustrative**; do not treat three points as a design standard. If V3 roamed to **AP-B/another channel**, results are no longer a pure distance comparison from AP-A; log the BSSID change explicitly and inspect roaming.

### 5.3. Checking Client Transmit Direction Too

Strong AP power/antennas giving the client strong RSSI **does not prove the uplink from client to AP is equally strong**. Phones, IoT sensors, or power-saving laptops have different transmit power, antenna counts, and transceiver capabilities than APs. For unstable links, compare **AP-measured client RSSI**, uplink/downlink retries, and AP logs when available instead of relying solely on phone signal bars.

## 6. Collecting Evidence with Client and AP Tools

The commands below prioritize **reading current state**. Select the right interface name, SSID/BSSID, and permissions; avoid changing config or running continuous scans while the network is overloaded.

### 6.1. Windows

Open Command Prompt or PowerShell:

~~~powershell
# Read current Wi-Fi connection details
netsh wlan show interfaces

# List networks/BSSIDs visible at scan time.
# May trigger a scan, so use sparingly.
netsh wlan show networks mode=bssid

# Check IP, gateway, and DNS once connected to Wi-Fi
Get-NetIPConfiguration
~~~

In `netsh wlan show interfaces`, inspect SSID, BSSID, radio type, channel, signal indicator, receive/transmit rates, and connected state. Field names vary by Windows build/driver. **Signal is typically a percentage**; do not arbitrarily convert it to dBm. BSSID is the MAC identifying a BSS/radio, showing whether the client is on the expected AP.

### 6.2. Linux

First identify the actual Wi-Fi interface name:

~~~bash
iw dev
ip -br link
~~~

Assuming the interface is `wlan0`:

~~~bash
# Current link: BSSID, SSID, frequency, signal, tx bitrate if provided by driver.
iw dev wlan0 link

# View current link and IPv4 without changing settings.
ip -4 address show dev wlan0
ip -4 route

# Read active regdomain; do not change country/regdomain.
iw reg get

# If using NetworkManager, inspect device properties.
nmcli device show wlan0
~~~

`iw dev wlan0 link` may omit noise floor or retries; available fields depend on chipset/driver. If you need other BSSIDs, `nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list ifname wlan0` can help, though scan/cached results depend on NetworkManager; note timestamps and limit repeated scans.

Never run commands to change regulatory domain, tweak Tx power, or put a user-serving card into monitor mode just to collect metrics. Enabling monitor mode can disrupt normal connectivity on some systems.

### 6.3. AP and Wi-Fi Controller

Depending on vendor, retrieve equivalent details:

- **Client association history:** SSID/BSSID, AP, channel, band, association duration, roaming, disconnects, reason codes.
- **Radio statistics:** channel utilization, airtime, retries, PHY/MCS, noise floor, channel changes, current power and bandwidth.
- **RF events:** DFS/radar, radio errors, automatic channel/power shifts, backhaul loss, or AP reboots.
- **Security:** authentication/802.1X, policy, client isolation, and DHCP snooping if logged.
- **Uplink:** AP Ethernet interface and switch port, mesh backhaul, errors/CRC/uplink congestion.

A BSSID in AP logs may differ from what the user currently sees after roaming or an AP radio change; correlate by **authorized MAC/client ID, UTC timestamp, and exact BSSID**, while protecting identifying data per organizational policy.

### 6.4. Measuring Path Quality Without Overloading

After collecting radio data, send a small number of packets to the gateway and a safe read-only internal endpoint. Examples:

~~~powershell
# Windows: do not run continuous infinite pings
ping -n 5 -w 1000 192.168.10.1
~~~

~~~bash
# Linux: limit to 5 requests with per-request timeout.
ping -c 5 -W 1 192.168.10.1
~~~

**Read properly:** blocked or rate-limited ICMP can produce ping timeouts even when application TCP works. Pinging only the gateway spans both wireless and AP→gateway; it does not isolate radio interference completely. Test an internal point near the AP/gateway if permitted; compare with Ethernet or a spot near the AP to see what changes.

**Do not run back-to-back speed tests on an already congested production network.** Active throughput tests consume airtime and can disrupt other users' calls; when necessary, predefine duration, max load, measurement point, and time window.

## 7. Interpreting Results by Cause Category

| Cause group | Common signs | Evidence needed before concluding |
| --- | --- | --- |
| **Distance / obstacles** | RSSI/SNR worsen moving away or behind walls, retries climb, failure zone fixed by location | Measure same client/BSSID, compare near vs far, log obstacles and other clients |
| **Crowded channel** | Relatively good RSSI yet high channel utilization/airtime, latency spikes at peak hours | Time-series AP radio stats, client load, surrounding BSSIDs |
| **Non-Wi-Fi interference** | Busy time spikes or periodic packet loss not matching known Wi-Fi traffic | Band-matched RF logs/spectrum analyzer when permitted; correlate events |
| **DFS / auto channel shift** | Client loses BSSID or roams right as AP switches channels | DFS/channel change logs, before/after channels, and timestamps |
| **Roaming / sticky client** | Distant client clings to old BSSID, or switches BSSIDs rapidly disrupting apps | Association history, old/new AP RSSI, and client logs |
| **Client lacks band support** | Does not see 5/6 GHz BSSID despite AP broadcasting; other machines see it | Radio/driver model, band/channel capabilities, and regulatory domain |
| **AP backhaul/uplink fault** | Multiple clients near AP with good RSSI are still slow; same AP affected | Uplink link/counters, switch, mesh backhaul, gateway, AP CPU |
| **DHCP/DNS/application** | RSSI/retries normal, yet cannot get IP or hostnames fail to resolve | DHCP lease/logs, routes, DNS responses, TCP/TLS/HTTP, request IDs |

Remember **correlation does not prove causation**: multiple clients reporting errors in a far corridor room with low RSSI is a strong signal, yet you still must check AP uplink, roaming, client drivers, VPN, and peak-load windows.

## 8. Low-Impact Isolation Workflow

### Step 1 — Lock Down Incident Context

Record user/device, SSID, BSSID, location, UTC time, band/channel, AP/controller, failing application, frequency, driver version, and areas **not experiencing issues**. Note if the device uses VPN, captive portal, or proxy.

### Step 2 — Preserve Current State

Before changing APs, band steering, channels, power, width, or adding mesh nodes, capture radio/association state, channel plan, channel-change logs, retries/airtime, and active configuration. Photograph/sketch AP and obstacle layout and save authorized measurements.

### Step 3 — Verify Which BSSID the Client Actually Uses

Do not write just "Office SSID." One SSID can be broadcast by many APs across multiple bands. Log BSSID/frequency/channel and check if the client roams between APs at the time of failure. Matching SSID names do not guarantee identical VLANs or policies.

### Step 4 — Measure at Two or Three Control Locations

Use the same device and low-load test activity; record RSSI/SNR/retries, BSSID, band, channel, latency, and app outcome. Compare against a spot near the AP or another healthy machine. Whenever BSSID changes, mark it as a different test condition and analyze roaming separately.

### Step 5 — Separate Radio from Uplink and Services

If V1 near the AP is also slow while RSSI/SNR are good, inspect **airtime/channel**, AP CPU, backhaul/uplink, and DHCP/DNS/gateway. If only V3 far from the AP is slow, prioritize coverage/obstacle hypotheses while still verifying with radio metrics and controls.

### Step 6 — Pick a Hypothesis-Discriminating Test

For instance, distinguishing co-channel interference from slow AP uplink:

- Inspect airtime/radio retries during failure hours vs normal hours.
- Compare several machines on the same AP at differing distances, or an authorized Ethernet path to the same internal network.
- If radio stats are clean while the AP uplink logs errors/CRC, upstream faults are supported; changing channels is not the right first step.

### Step 7 — Propose a Scoped Change and Verify

Options **may** include repositioning APs, adding an AP after a coverage survey, choosing a less busy permitted channel, tuning channel width, adjusting band steering, fixing mesh backhaul, or repairing uplink. **Do not default** to cranking up transmit power or enabling wide channels as a fix: that can raise co-channel interference and leave weak client uplinks behind.

Before changing, document old config, schedule, affected devices, stop conditions, rollback steps, and comparison metrics. Change **one variable at a time where possible**, keeping control conditions intact.

## 9. Practice Scenarios

### Scenario A — Far Corridor Area Is Slow

**Context:** users at the near end of the corridor work fine; three desks at the far end show "full Wi-Fi bars" yet video calls stutter.

**Illustrative** data:

~~~text
V1, near AP-A:     BSSID A, 5 GHz channel 44, RSSI -53 dBm, SNR 31 dB,
                   low retries, stable gateway ping
V3, corridor end:  BSSID A, 5 GHz channel 44, RSSI -79 dBm, SNR 12 dB,
                   high retries, gateway ping shows jitter/loss
~~~

**Observation:** on the same BSSID and test window, signal drops and retries rise at the distant spot behind multiple walls. **Priority hypothesis:** coverage or obstacles degrade 5 GHz quality at V3. **Not yet concluded:** AP is broken or channel 44 is always bad.

**Next tests:** measure right on the other side of the partitions, check another client at V3, inspect uplink/downlink radio logs. Consider placing an AP closer to users if survey confirms poor coverage; avoid forcing everything onto 2.4 GHz without checking its load.

### Scenario B — Strong RSSI Yet Very Slow During Peak Hours

~~~text
12:00–13:00:
  Client RSSI: -55 to -62 dBm
  Channel utilization: high for most of the measurement cycle
  Retries rising, channel access wait times rising
  Multiple APs and clients on the same band/channel nearby
22:00:
  Similar RSSI, channel utilization drops
  Network tasks run steadily
~~~

**Interpretation:** signal strength is not the sole issue; evidence aligns with airtime scarcity / busy channel. **Not yet confirmed:** which AP is the culprit or whether changing channels alone resolves it. Correlate per-radio traffic, neighbor BSSIDs, non-Wi-Fi interference, and active client count. Consider redesigning channels and channel widths per coverage design, re-measuring both off-peak and peak hours.

### Scenario C — Laptop Drops Wi-Fi Periodically on a DFS Channel

AP logs:

~~~text
09:17:00  5 GHz Radio: DFS event detected, initiating channel switch
09:17:03  Client leaves BSSID A; scans and reconnects to another BSSID
09:17:08  Client reconnects, application recovers
~~~

**Observation:** client drop aligns with the AP's DFS event. **Hypothesis:** channel switching contributed to disconnection. Verify AP/client logs, old/new channels, client support, and regional rules. Moving to a non-DFS channel should **only be done if allowed by the plan and without violating spectrum rules**; afterward monitor drop counts and load on the new channel.

### Scenario D — Phone Sees SSID While IoT Device Misses 5/6 GHz

A phone sees the 5 GHz/6 GHz network, while an IoT sensor has only a 2.4 GHz radio.

**Right conclusion:** the sensor may not support the band of that BSSID. Check device model, security mode, valid channels, whether the SSID broadcasts on 2.4 GHz, and VLAN/IoT design. **Do not conclude the AP is faulty** simply because two clients display different SSID lists.

### Scenario E — Good Signal Yet Weak Mesh Backhaul

Two laptops connect to the same mesh node with RSSI around −55 dBm and low access-radio retries; both have slow Internet. Meanwhile, the mesh controller logs that backhaul to the root node has low RSSI, high retransmissions, or shares an overloaded channel.

**Investigation direction:** client-to-node may be healthy while the **node → root AP** path limits speed. Check node placement, obstacles along the backhaul path, backhaul radio, Ethernet uplink if available, and a bounded internal test. Adding another node behind a weak backhaul may not help; review end-to-end topology.

### Scenario F — Strong Wi-Fi Yet Only One HTTPS Service Fails

Client logs stable SSID/BSSID and radio; gateway ping and internal traffic are normal; cURL to the service returns a TLS certificate name mismatch or HTTP 503.

**Bounded conclusion:** current evidence prioritizes inspecting TLS/HTTP, gateway, proxy, or backend; Wi-Fi fault is unproven. Save exit code, HTTP status, verbatim message, request ID, and timestamp; avoid changing Wi-Fi channels to fix a certificate error or HTTP 503.

## 10. Measurement Log and How to Present Conclusions

~~~text
Incident ID:
UTC time and impact duration:
Client: model, OS/driver, radio capabilities:
Connected SSID and actual BSSID:
AP/controller, location, and radio ID:
Band, frequency/channel, channel width, DFS events:
Measurement locations (V1/V2/V3), distances, obstacles:
RSSI (unit), noise floor, SNR if available; tool reporting method:
Tx/Rx PHY rate, MCS, retries, airtime/channel utilization:
Client count, radio load, and measurement timestamps:
Roaming/association/disassociation, reason codes:
IP/gateway/DNS/SSID VLAN:
Bounded ping/latency/loss to gateway/internal host:
AP uplink/mesh backhaul status:
Verbatim application error message, HTTP status/exit code:
Observations E1/E2/E3 and sources:
Hypotheses H1/H2; supporting and refuting evidence:
Control tests and impact limits:
Change (if any), prior config, rollback plan:
Before/after metrics under identical conditions:
Conclusion within evidence bounds / next steps:
~~~

Example of a verifiable conclusion:

> "At desk V3 from 02:10 to 02:20 UTC, the client connected to BSSID A on 5 GHz channel 44 with RSSI around −79 dBm and rising retries, while V1 near the AP achieved −53 dBm and low retries. Moving the same client to V1 reduced packet loss to the gateway. Data supports the hypothesis of radio path attenuation to V3; radio utilization and other clients must be correlated before deciding to relocate the AP."

Avoid stating "AP is definitely dead," "5 GHz channel is broken," or "move everything to 2.4 GHz to fix it" without controls and an evaluation plan.

## 11. Self-Assessment Exercises and Answers

### Exercise 1 — Is 5 GHz Always Better Than 2.4 GHz?

A user in the room next to the AP gets faster 5 GHz; another behind two walls sees 5 GHz signal drop while 2.4 GHz is steadier. What is the correct conclusion?

**Answer:** both outcomes can simultaneously be true. 5 GHz offers more channel choices and is often less crowded than 2.4 GHz, yet attenuation over distance and obstacles is usually higher under equal conditions. Measure RSSI/SNR, retries, airtime, and actual usage at each spot; never pick a band solely by name or theoretical speed.

### Exercise 2 — RSSI −55 dBm Yet Slow

RSSI is around −55 dBm and SNR is high, yet access slows from 12:00–13:00 and the radio reports nearly continuous channel busy. Which hypothesis takes priority?

**Answer:** airtime congestion / crowded channel or scheduled interference has stronger backing than "weak signal." Collect radio utilization, client count, retries, backhaul load, and an off-peak control. Strong RSSI does not guarantee free airtime for transmission.

### Exercise 3 — Widening from 40 to 80 MHz

A 5 GHz AP sits on a dense office floor. Staff propose changing 40 MHz to 80 MHz to "double real speed." Is this sound?

**Answer:** there is no such guarantee. Wider channels can raise PHY rates in clean spectrum, yet consume more spectrum, reduce channel reuse, and can increase interference/contention. Check channel plan, busy levels, SNR, and client capability; run a controlled canary test if approved and compare throughput/latency/airtime before and after.

### Exercise 4 — Machine Does Not See 6 GHz BSSID

A laptop supports Wi-Fi 6 on 2.4/5 GHz yet does not see the 6 GHz network; a newer phone sees it. What should you do?

**Answer:** verify whether the laptop actually has **6 GHz** hardware (compatible Wi-Fi 6E/7), driver/OS support, security policy, regulatory rules, and AP channel; plain Wi-Fi 6 does not ensure 6 GHz support. Never alter country/regulatory domain manually just to make channels appear.

### Exercise 5 — Two Laptops on Same SSID, One Slow

Laptop A is at −57 dBm on BSSID A, laptop B is at −76 dBm on BSSID B; both show SSID "Office." Can we conclude one AP is broken?

**Answer:** not yet. Same SSID can still mean different BSSIDs, locations, bands, and possibly channels/backhaul. Capture timestamps, distances, channel utilization, retries, link speeds, and each AP's uplink; test controls at the same spot or move one client across spots if appropriate.

### Exercise 6 — Good Ping Yet HTTP 503

A laptop near the AP has stable radio and clean gateway replies; an API returns HTTP 503. What should the next step be?

**Answer:** inspect HTTP responses, proxy/gateway, and backend using request IDs, UTC timestamps, and service health. HTTP 503 is an HTTP-layer response; do not assume a Wi-Fi channel cause. Wi-Fi could still affect general latency, though there is no evidence it is the primary cause.

## 12. Wi-Fi Isolation Checklist

- [ ] I recorded the **exact SSID, BSSID, AP, band, channel, channel width, and location** at the time of failure.
- [ ] I separated **signal level** (RSSI), **quality** (SNR, retries), and **load contention** (airtime/channel utilization).
- [ ] I did not treat Windows signal percentage as equivalent to another device's dBm.
- [ ] I checked client support for 2.4/5/6 GHz, security standards, and permitted channels.
- [ ] I reviewed DFS/channel-change events, roaming, and association/disassociation logs during disconnects.
- [ ] I measured at **multiple locations** with obstacle notes and compared against a control point, logging BSSID changes.
- [ ] I checked both **client uplink**, AP backhaul/uplink, and the path to the gateway.
- [ ] I avoided repeated scans, back-to-back speed tests, or heavy load tests while the system was congested.
- [ ] I did not disable DFS, change regulatory domain, or boost transmit power by guesswork.
- [ ] I saved pre-change state, changed one variable at a time where possible, and re-measured with identical criteria.
- [ ] I separated **radio** issues from DHCP, VLAN, DNS, routing, TCP, TLS, and HTTP before concluding.

**Lesson summary:** effective Wi-Fi analysis requires recording the exact BSSID, band/channel, location, and radio quality at failure time. Combining RSSI/SNR, retries, airtime, obstacles, channel-change/roaming logs, and bounded network tests lets you distinguish coverage or interference problems from network or service issues behind the AP, then apply verifiable changes.
