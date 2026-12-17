# Distinguishing NIC, Driver, Firmware, and Switch Port Faults

## 1. The Problem: "Network Loss" Does Not Identify Which Component Failed

A host on an internal network suddenly loses connectivity, repeatedly drops and reconnects, or transfers at only a few Mbit/s despite a 1 Gbit/s Ethernet design. These symptoms can stem from the **NIC** (network interface card), the **driver** (OS kernel/device driver), NIC **firmware**, the **switch port**, or accompanying physical media such as copper cabling, connectors, optical modules, and patch panels.

They are easily confused because they often produce identical symptoms at the application layer: DNS timeouts, TCP retransmissions, VPN drops, or HTTP failures to load. In the **NETWORK_TROUBLESHOOTING** module, the goal is to establish **evidence-backed scope and failure mechanisms**, then correlate measurements, logs, and controlled tests rather than guessing "bad NIC" and simultaneously updating drivers, swapping cables, and reconfiguring switches.

**Learning objectives:** After this lesson, you will be able to:

1. Distinguish the functions and boundaries of the NIC, driver, firmware, switch port, and physical transmission medium.
2. Accurately read link state, speed/duplex, error counters, OS messages, and switch logs.
3. Select controlled comparison tests to separate NIC hardware faults from driver/firmware software bugs and switch port faults.
4. State conclusions calibrated to certainty while avoiding unverified configuration changes.

Commands in this lesson are primarily for **observation**. Never run firmware updates, driver rollbacks, port shutdown/no shutdown, speed/duplex edits, NIC resets, or cable moves on production links without authorization and an impact-control plan.

## 2. Understanding Responsibility Boundaries of Each Component

~~~mermaid
flowchart LR
    A["Application / TCP/IP stack"] --> B["NIC driver in the OS"]
    B --> C["NIC: MAC, PHY, buffers, DMA"]
    C --> D["Cable / connector / optical module"]
    D --> E["Switch port: PHY, MAC, ASIC"]
    E --> F["Switch OS / firmware / port policy"]
    G["NIC firmware"] -. "Controls NIC functions" .-> C
~~~

| Component | Role | Common Failure Modes | Indicators to Observe |
| --- | --- | --- | --- |
| **NIC (hardware)** | Interfaces with system bus, sends/receives frames, performs MAC/PHY and model-specific offloads | Faulty PHY, defective buffers/DMA path, damaged connector, overheating, card dropping off bus | Unstable OS detection, device errors, link lost across multiple known-good cables/ports, recurring hardware faults |
| **NIC driver** | Bridges OS and hardware: initialization, queues, interrupts, DMA, offloads, link/counter reporting | OS version incompatibility, reset/hang bugs, offload bugs, interrupt handling bugs, crashes | Kernel/driver logs, adapter resets, TX timeouts, errors starting after driver update, behavior varying by OS/driver |
| **NIC firmware** | Embedded software running on microcontroller/logic inside certain NICs managing vendor-defined functions | Version bugs, driver/firmware mismatch, resets under heavy load, link-negotiation or offload defects | `firmware-version`, release notes, management/driver logs, recurring issues on a specific version combination |
| **Switch port** | Terminates link at opposite end, forwards frames, enforces port/VLAN/QoS/security policies | Port shutdown/err-disabled, faulty PHY, unexpected speed/duplex/FEC config, forwarding issues, policy drops | Admin/oper state, flaps, counters, port logs, config, outcome when moving to a control port |
| **Transmission medium** | Copper cabling, RJ45 plugs, patch panels, SFP/optics, fiber strands, and intermediate connections | Bent/broken conductors, loose plugs, EMI, incompatible optics, optical attenuation, swapped pairs | CRC/FCS/symbol errors, link flaps, failures following cable/module/span, optical readings where supported |

**Important:** "CRC on the switch" does not mean "faulty switch." CRC/FCS counters typically increment on the **side receiving corrupted frames**, while the corruption source could be the transmitter, copper/fiber path, optical module, or the receiver itself. Similarly, a "driver reset" log entry could mean a driver bug **or** the driver recovering from a hardware/firmware fault.

### 2.1. Distinguishing Driver and Firmware

The driver runs under OS control (e.g., a Windows driver or Linux kernel module). Firmware generally runs inside the device; some NICs use immutable firmware, some load firmware at initialization, and some store updatable firmware in flash. Driver and firmware operate together, so **version compatibility** matters more than simply looking at newer vs. older versions.

Examples:

- If a new driver introduces errors on the exact same NIC, firmware, and switch port, there is **correlation with the driver change**, though you must check whether offload settings, OS policies, or workload shifted simultaneously.
- If multiple hosts with the same NIC model and firmware experience TX timeouts under heavy load while another firmware version does not reproduce under equivalent conditions, that is **evidence to investigate firmware**. You cannot declare root cause without checking release notes and controlled validation.
- If a switch port is disabled by port-security policy, the NIC and driver may be operating completely normally. "Link down" in that case reflects switch policy, not an electronic defect.

### 2.2. Physical Boundaries Do Not Align Exactly with OSI Layers

An incident displaying physical-layer symptoms can originate from higher-layer decisions: switch port security, wrong VLAN, QoS drops, or STP config. Conversely, physical faults trigger TCP retransmissions, DNS timeouts, and TLS handshake failures. Inspect **root events near the failure timestamp** and cross-layer relationships; never treat the layer diagram as an absolute rule that a fault belongs solely to one layer.

## 3. Starting with Scope and Timestamps

Before inspecting devices, record:

- **Source/destination and impact:** Which host, which NIC, which switch/port, connecting to which service; total outage or just one application?
- **Failure pattern:** Always down, flapping, link up with no frames, lower speed than expected, occurring only under load or after sleep/wake?
- **Blast radius:** One host, every host on one switch, one optical module, one VLAN, or one cable path?
- **Timing:** Start/end with time zones, flap cadence, related event logs, driver/firmware updates, switch swaps, or recent cabling maintenance.
- **Control/baseline:** Healthy host on an adjacent port, verified good cable, stable driver/firmware version running on an equivalent host.
- **Risk level:** Does the link carry server, uplink, redundant, or production traffic? Unplugging cables or moving ports can disrupt services.

Example of a useful initial report:

> 09:12–09:27 (UTC+7), workstation WS-17 on Ethernet repeatedly lost link ~2–4 times/minute; switch SW-Access-02 port Gi1/0/12 logged the exact same link down/up count. Only WS-17 lost connectivity; other hosts on the switch stayed stable. Neither NIC nor switch port concluded yet; collecting counters and checking cabling path.

Avoid writing "bad driver" simply because a user sees a network exclamation icon. That icon may reflect Internet reachability, IP assignment, or service access rather than directly identifying faulty hardware.

## 4. Classifying Which Symptom Group Applies

| Symptom | Priority Area | Not Yet Proven |
| --- | --- | --- |
| OS does not see the NIC at all; device missing from bus or PnP/PCIe error | NIC/bus/power, driver init, firmware | Cannot call the physical card dead if driver is missing or device is disabled |
| NIC present yet `operstate=DOWN` / "Media disconnected"; switch also reports link down | Physical path, PHYs on both ends, port admin state, autoneg, power | Not yet determined which end failed |
| Link toggling up/down repeatedly on both host and switch | Cable/connectors, NIC PHY, switch PHY, optics, autoneg, EEE/power | Link flap is a symptom; does not independently prove a firmware bug |
| Link stays up yet CRC/FCS or symbol errors appear at receiver | Physical transmission quality, optics/cable, transmitter/receiver, speed/FEC/duplex | Switch counters alone cannot blame the switch |
| Link up, no physical errors, yet host fails to get an IP | DHCP/VLAN/port security/ACL/driver/OS | Do not assume a faulty NIC |
| Adapter resets / TX timeouts start after driver update | Driver, firmware compatibility, offloads, NIC, workload | Update timestamp creates a hypothesis, not automatic proof of causation |
| Port err-disabled/security-blocked or administratively down | Switch configuration/policy | No evidence of NIC failure before testing the rest |
| Negotiated speed only 100 Mbit/s instead of 1 Gbit/s | Cable/pair quality, capabilities of both ends, auto-negotiation config | Cannot conclude bad cable if port is capped at 100 Mbit/s |
| Expected link speed yet poor throughput under load | Discard counters, pause frames, CPU/interrupts, queues, congestion, offloads, app | 1 Gbit/s link speed does not promise 1 Gbit/s goodput |

**Reading "link up" accurately:** PHYs on both ends established link per the media's mechanism. It **does not prove** frames traverse the right VLAN, DHCP works, DNS resolves, or TCP/443 connects.

## 5. Collecting Host-Side Data: Windows

> Examples use adapter name `Ethernet` for illustration. On real machines, first confirm exact `Name` and `InterfaceDescription`; there may be multiple physical NICs, VLAN interfaces, bridges, NIC teams, or virtual adapters.

### 5.1. Status, Speed, and Adapter Details

~~~powershell
# Physical NICs detected by Windows
Get-NetAdapter -Physical |
    Format-Table Name, InterfaceDescription, Status, LinkSpeed -AutoSize

# Inspect one adapter's details
Get-NetAdapter -Name "Ethernet" |
    Format-List Name, InterfaceDescription, Status, LinkSpeed, DriverInformation

# Inspect IP config (to separate link state from addressing issues)
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
~~~

`Status` and `LinkSpeed` show how Windows perceives link state, while `DriverInformation` (if provided by the driver) may show version metadata. OS-reported `LinkSpeed` is the **nominal link rate**, not actual data throughput.

If the adapter is missing from `Get-NetAdapter`, do not stop at "fried NIC." Inspect system/PnP devices, BIOS/UEFI hardware settings, and detection logs (within authorized access).

### 5.2. Counters and Event Logs

~~~powershell
# RX/TX, error, and discard counters if supported by adapter
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Driver-exposed advanced properties
Get-NetAdapterAdvancedProperty -Name "Ethernet" |
    Select-Object DisplayName, DisplayValue

# List network devices and PnP status
Get-PnpDevice -Class Net |
    Select-Object Status, FriendlyName, InstanceId

# Driver info checkable independently via WMI/CIM
Get-CimInstance Win32_PnPSignedDriver |
    Where-Object { $_.DeviceClass -eq 'NET' } |
    Select-Object DeviceName, DriverVersion, DriverDate, Manufacturer, InfName
~~~

Counter names vary by driver, NIC, and Windows version. Never treat missing fields or zero values as guaranteed absence of errors; some drivers do not expose or support full counters.

Inspect logs **within the exact incident time window**:

~~~powershell
# View System events over the last 2 hours; filter manually by adapter/driver
Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    StartTime = (Get-Date).AddHours(-2)
} | Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

System logs can be lengthy, so operationally filter further by **ProviderName**, `Id`, or `Message` text matching the identified driver. Messages like "network link is disconnected", "adapter reset", or "device could not start" should be aligned with switch timestamps and hardware status. PnP errors (e.g., device failed to start) differ from a healthy NIC failing to obtain DHCP.

**Never unconditionally run** `Disable-NetAdapter`, `Restart-NetAdapter`, or reinstall drivers during initial measurement: doing so drops connectivity and can erase transient clues.

## 6. Collecting Host-Side Data: Linux

### 6.1. Identifying Physical NICs and Status

~~~bash
# List interfaces, status, and addresses
ip -br link
ip -br addr

# View detailed state of an example interface
ip -d link show dev enp3s0

# Driver, version, firmware (if supported), and bus-info
sudo ethtool -i enp3s0

# Speed, duplex, autoneg, and link state
sudo ethtool enp3s0
~~~

**Hypothetical** sample output:

~~~text
Settings for enp3s0:
    Supported link modes:  100baseT/Full 1000baseT/Full
    Advertised link modes: 100baseT/Full 1000baseT/Full
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes

driver: igb
version: ...
firmware-version: ...
bus-info: 0000:03:00.0
~~~

On some NICs/drivers, `firmware-version`, `Speed`, or `Duplex` may be blank, unsupported, or show unknown values. **Do not treat blank fields as proof of faulty firmware.** Driver version depends on kernel and OS build; assess compatibility against the exact model, OS, and vendor documentation.

`ip link` can display `state UP` (interface operational state) separately from the `LOWER_UP` flag (lower-layer physical signal); `UP` in the flags list may also merely indicate administrative enablement. Inspect all fields plus NIC/switch link status to avoid confusing "admin up" with "cable has signal."

### 6.2. Error Counters and Driver/Kernel Logs

~~~bash
# Aggregate RX/TX counters; include extra detail if OS supports -s -s
ip -s -s link show dev enp3s0

# NIC/driver-specific counters; field names depend on hardware
sudo ethtool -S enp3s0

# Recent kernel logs related to interface/driver
journalctl -k --since "2 hours ago" |
    grep -Ei 'enp3s0|igb|link.*(down|up)|reset|timeout|firmware|pci'

# Inspect PCIe hardware and bound kernel driver
lspci -nnk
~~~

Example: `rx_crc_errors` increments by 120 in 5 minutes alongside link flaps during the application failure window. This makes the **physical transmission path** a strong hypothesis, though you still must compare the switch side, inspect cabling/optics, and check speed negotiation to locate the fault point.

Some commands may be unavailable or require elevated read permissions; on non-systemd distributions, use the equivalent syslog/`kern.log` source instead of `journalctl`. Do not draw uniform conclusions from counter names because every driver implements and updates counters differently.

### 6.3. Deeper Settings When Suspecting Hardware/Firmware

~~~bash
# Inspect current offload features (read-only)
sudo ethtool -k enp3s0

# Inspect pause/flow-control supported by NIC
sudo ethtool -a enp3s0

# Inspect EEE if supported by NIC and driver
sudo ethtool --show-eee enp3s0

# For optical modules supporting Digital Optical Monitoring
sudo ethtool -m enp3s0
~~~

`ethtool -m` output is meaningful only when the module/driver exposes data and must be evaluated against the specific optics model's thresholds, fiber type, speed, and optical budget. Low Rx optical power may stem from dirty fiber, attenuation, connectors, remote transmitter, or local receiver; it does not immediately prove a bad switch port.

Offloads, pause frames, EEE, interrupt moderation, and RSS can affect performance or link behavior depending on hardware. **Inspect status before making changes.** Disabling features just to "test" on a production host can alter CPU load, throughput, and packet handling, impacting other workloads.

## 7. Collecting Switch-Side Data

Locate the **exact physical port** serving the affected host or uplink. Use cabling diagrams, patch panel records, LLDP/CDP if enabled, and MAC/port tables to confirm. Never assume an old port name in a ticket remains accurate after past cable moves.

### 7.1. Reading Port Signals

| Data to Collect | Purpose | Interpretation |
| --- | --- | --- |
| Administrative state / operational state | Separate admin-disabled ports from physical signal loss | "admin down" is a config choice; "oper down" can be signal loss or policy |
| Negotiated speed/duplex, auto-negotiation, FEC | Verify capabilities and negotiation on both ends | Never force speed/duplex before verifying media type and compatibility matrix |
| `link up/down` events, flap count | Compare link loss timing on switch and NIC | Matching timestamps strengthen link-path hypothesis without naming which end failed |
| CRC/FCS, alignment, symbol/input errors | Detect corrupted frames on receive or poor signal quality | Inspect receive side, growth during failure window, and counters at both ends |
| RX/TX drops, discards, queue/buffer drops | Spot congestion, policy, or resource drops | Not all discards mean cable/NIC issues; inspect platform-specific reasons |
| Port security, BPDU guard, err-disable, ACL | Check whether protection/policy acted | Policy actions can halt forwarding even while PHY stays active |
| Optical DOM: Tx/Rx power, temperature, bias, alarms | Investigate optical modules and fiber | Compare against valid thresholds for transceiver type and reach |
| Switch logs and config timestamps | Correlate port with events and changes | Check whether switch clock aligns with client timestamps |

### 7.2. Cisco IOS-Style Switch Command Examples

The commands below are **read-only syntax examples** typical on many Cisco IOS-like devices; actual commands vary by product family, OS version, and privileges. Do not treat them as universal syntax across all switches:

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 counters errors
show running-config interface GigabitEthernet1/0/12
show logging
show mac address-table interface GigabitEthernet1/0/12
show interfaces transceiver detail
~~~

Some devices lack `counters errors` or `transceiver detail`; on others, err-disable status, DOM, FEC, and port security live under separate commands. Consult the model documentation to retrieve the right data.

**Never run** `clear counters` before recording baseline numbers: it erases time-series comparison baselines. If resetting counters is required during a controlled test, record before/after values, port scope, and exact timestamps with administrator approval.

## 8. Reading Counters Over Time: Patterns Matter More Than Totals

A value like `CRC errors = 500` may have accumulated weeks ago. To know whether it relates to the current incident, measure the **delta over time**:

\[
\Delta E = E(t_2)-E(t_1),\qquad
r_E=\frac{\Delta E}{t_2-t_1}
\]

Where `E` is the error counter; `r_E` has units of errors/second when time is measured in seconds. When counters reset, wrap, or hardware is replaced, simple subtraction becomes invalid; record uptime and reset events.

Hypothetical example:

| Observation Point | 10:00 | 10:05 | Delta |
| --- | ---: | ---: | ---: |
| Host NIC: RX CRC (if reported) | 2 | 3 | +1 |
| Switch port: RX CRC/FCS | 15 | 195 | +180 |
| Switch port: input discards | 3 | 3 | 0 |
| Switch link down/up transitions | 0 | 6 | +6 |

The data shows frame corruption appearing **at the switch receive side** alongside link flaps over 5 minutes. It points investigation toward **host → switch**, without yet isolating cabling, host NIC transmitter, switch receiver, or NIC/driver accounting. Verify with control cables/ports and logs/counters.

Note that host and switch counters **do not necessarily share identical definitions**: switches may count bad-FCS frames at PHY/MAC; NICs may drop corrupted frames before the driver sees them; some platforms group errors, drops, FEC corrections, or pause frames differently. Never sum counters from both ends as if they counted the same event.

### 8.1. Commonly Misinterpreted Counters

- **CRC/FCS errors:** Received frame failed error checking; typically points to signal/media/PHY quality or transmitter, yet cannot identify the faulty component alone.
- **Symbol/PCS errors:** Physical-layer or line-encoding decoding errors, often useful when checking media/FEC.
- **Discards/drops:** Frames/packets dropped due to full queues, buffers, policies, or oversubscription; cannot be blamed automatically on cabling.
- **Collisions / late collisions:** Meaningful primarily in shared-medium or legacy half-duplex Ethernet; on modern full-duplex networks, do not rely on this number alone to declare "duplex mismatch" without verifying configs and platform details.
- **TX timeout / reset:** Driver message indicating transmit progress stalled across DMA/queues/firmware; correlate PCIe, kernel logs, firmware, load, and counters.
- **FEC corrected/uncorrected:** Depends on optical standard/speed. Errors repaired by FEC **do not equal** MAC-layer frame loss; growth rate and uncorrectable errors must be compared against thresholds.

## 9. Isolation Workflow Using Controlled Comparison Tests

~~~mermaid
flowchart TD
    A["Record symptoms, timestamps, scope, and physical mapping"] --> B{"Does the OS detect the NIC stably?"}
    B -->|No| C["Check PnP/PCIe, driver load, firmware, power, and hardware"]
    B -->|Yes| D{"Do host and switch both report link up?"}
    D -->|No or flapping| E["Compare admin/oper state, speed, cable/optics, PHY, logs on both ends"]
    D -->|Yes| F["Read counter deltas, IP/DHCP, VLAN, TCP, and test service protocol"]
    C --> G["Change one authorized variable, test with control component"]
    E --> G
    F --> G
    G --> H{"Which component do symptoms follow?"}
    H -->|Follows NIC/host| I["Investigate NIC, driver/firmware, and host config"]
    H -->|Follows port| J["Investigate port, switch config, module/ASIC"]
    H -->|Follows cable/media| K["Investigate cable, terminations, optics"]
    H -->|Unclear| L["Gather more logs/captures/counters and controls"]
    I --> M["Confirm hypothesis, re-run exact verification test"]
    J --> M
    K --> M
    L --> M
~~~

### Step 1 — Set Two Synchronized Observation Points

On the host, collect NIC status, driver logs, and counters. On the switch, inspect the **matching port**: admin/oper state, negotiated speed, flaps, RX/TX errors, policies, and logs. Synchronize or record clock offsets between systems; if host logs are in UTC and switch logs are in UTC+7, normalize timestamps before claiming events coincided.

Save before/after readings around the failure window. If link is down, ARP/DNS/HTTP errors merely reflect upper-layer consequences; analyze the broken physical segment first. If link is stable, inspect VLAN, DHCP, IP/routing, TCP, TLS, and HTTP to avoid misblaming the NIC.

### Step 2 — Choose a Single-Variable Test

When authorized to intervene on a test link or during a maintenance window, use **verified healthy control components**:

| Test | Kept Constant | Single Variable Changed | Distinguishing Observation |
| --- | --- | --- | --- |
| Try another compliant cable | Host NIC, switch port, config | Cable / patch cord | Errors stopping after cable swap supports cable/connector hypothesis; still check patch panel and stability |
| Move to control switch port with matching VLAN/policy | Host, NIC, cable (if patching permits) | Switch port | Errors staying on old port suggest port/config/PHY fault; compare policies, modules, and switch ASIC |
| Keep port/cable, use equivalently configured host/NIC | Switch port, cabling path | NIC / host | Errors following host suggest NIC/driver/firmware/OS; does not yet separate those sub-parts |
| Same NIC running verified OS/driver environment | Cable, switch port, hardware | Driver/OS per test design | Differences suggest driver/OS/compatibility; ensure comparable load and offloads |
| Same NIC model with different supported driver–firmware pair | Network path, load, and test | Version pair on equivalent test host | If only one combination fails, check compatibility matrix and release notes |
| Insert verified standard-compliant optical module/patch | End devices and config | Specific optic or fiber segment | Errors following module/strand narrow down media; ensure compatibility and optical safety |

**Limits of the "one variable" rule:** Moving a cable to another port can simultaneously change VLAN, policy, speed, PoE, transceiver, or path. Before treating it as a clean distinguishing test, confirm both ports share equivalent configuration and conditions. When identical conditions cannot be held, explicitly document all changed variables.

### Step 3 — Determine What the Fault "Follows"

- **Follows cable/path:** Fault appears with the same cable even when host and port change → prioritize media/terminations. Inspect patch panel, length, cable category, and optical modules.
- **Follows switch port:** Multiple known-good hosts/cables fail on the same port; moving to an identically configured port resolves it → prioritize port PHY, configuration, ASIC, and port optics.
- **Follows NIC/host:** Fault persists across multiple verified cables and ports → inspect NIC hardware, bus, driver, firmware, power, and OS.
- **Follows a driver/firmware version:** Hardware and load match yet one software/firmware pair fails → check published bugs, driver logs, and compatibility matrices before changing production.

"Errors stopped after unplugging and re-plugging" **does not prove** the cable was faulty: re-plugging simultaneously resets PHY/autoneg, clears transient state, shifts connector seating, and alters traffic load. An independent test is required to confirm.

## 10. Separating NIC Hardware from Driver and Firmware

This is the hardest boundary because a symptom like `TX queue timeout` can come from multiple layers.

### 10.1. When to Suspect NIC Hardware

Factors strengthening a hardware hypothesis:

- The OS loses device detection or logs recurring bus/PCIe errors despite a valid driver.
- The card fails to establish link across **multiple verified cables and ports**, while a second NIC over the exact same path works cleanly.
- The NIC reproduces failures across different compatible OS/driver environments under identical test conditions with no sign of switch misconfiguration.
- The card overheats, fails vendor hardware self-tests, or shows unstable hardware state.

**Limitations:** Working across multiple OSes/drivers adds evidence, yet shared firmware remains a variable; multiple cards of the same model can share a hardware/firmware bug. Avoid calling a "dead NIC" before ruling out power, cabling, bus, and configuration.

### 10.2. When to Suspect the Driver

- Errors appear immediately after a driver update, especially if logs show `driver reset`, `TX timeout`, or driver-related bugchecks.
- Hosts with the exact same NIC model and firmware behave differently with different driver versions under equivalent conditions.
- The issue ties to a driver-managed feature (e.g., offloads or interrupt handling) and disappears during standardized testing with authorized feature adjustments.

Collect **driver/OS versions**, NIC model and revision, time-aligned error logs, load, interrupts/CPU, and offload settings. Avoid generic advice like "install the latest driver": newer releases may not yet be certified by the server/hypervisor vendor for the installed firmware.

### 10.3. When to Suspect Firmware

- Incidents recur on a specific model/firmware build, especially with firmware hang/reset logs, queue faults, or vendor-documented known issues.
- The driver–firmware pair falls outside the supported compatibility matrix.
- Tests on **equivalent test hardware** show another supported version pair does not reproduce the issue under identical load/config.

NIC firmware and switch firmware are separate components: clarify **which device's firmware** is in question. Switch firmware can affect a group of ports, uplinks, FEC, or transceivers, while NIC firmware controls the host NIC. Both require checking release notes, bug IDs if any, and rollback procedures.

**Never update firmware mid-investigation during active measurement:** updates typically drop the link and may not roll back easily. Gather evidence first and schedule changes on test gear or within an approved maintenance window.

## 11. Real-World Scenarios and Reasoning Paths

### Scenario A — Link Flapping Follows Patch Cord

**Symptom:** A PC drops off the network 5–10 times per hour; both Windows and the switch log link down/up at the same timestamps.

**Sample data:** Switch port 1 logs 12 link flaps in 30 minutes; RX CRC rises by 60. Running with a verified replacement patch cord while keeping the same PC and port for an equivalent window yields zero flaps and flat CRC. Re-testing the old cord on a test link reproduces the fault.

**Assessment:** Evidence points toward the patch cord/connectors on that path. Inspect cable length, RJ45/patch panel condition, and cable quality with a certifier if available. One swap clearing errors is not conclusive alone because re-plugging also restarts autoneg.

### Scenario B — Switch Port Disabled by Policy

**Symptom:** An employee moves a PC to a new desk; the OS reports link lost and no applications work.

**Sample data:** `Get-NetAdapter` shows the NIC present with a valid driver. The switch shows the port `err-disabled` with a port-security violation event; on an authorized test port with proper config, the same PC/NIC/cable works.

**Assessment:** Evidence points to **switch port policy or configuration**, with no signs of NIC hardware failure. The network team must verify security policy and the violation trigger before re-enabling the port per procedure; never disable port security just to "test."

### Scenario C — Errors Appear After a Driver Update

**Symptom:** A server begins logging TX timeouts and NIC resets under heavy load after weekend maintenance.

**Sample data:** On the same model/firmware, host A running driver version N exhibits TX timeouts and lower throughput under standard load tests; host B running vendor-supported driver N-1 does not reproduce. Switch ports for both hosts run at expected speeds with zero FCS errors; host A's kernel logs show driver resets matching incident times.

**Assessment:** A **strong correlation with the driver N/firmware/workload combination** emerged; check known issues and offload/config differences. On a test host, validate rollback under an approved plan. Do not change production server drivers before assessing impact and gathering sufficient evidence.

### Scenario D — Only One Switch Port Shows Receive Errors

**Symptom:** A host connects at 1 Gbit/s yet transfers to the switch intermittently stall. No TCP errors occur to another subnet on a backup NIC, whereas the active port accumulates FCS errors.

**Sample data:** Host and cable are verified good. Moving to a control port with matching VLAN/policy eliminates errors. Connecting a different verified host and cable to the original port causes the switch to resume logging receive FCS errors. The test repeats over comparable load duration.

**Assessment:** The hypothesis blaming the **switch port/PHY, port config, or switch port optics** is strengthened. Inspect logs, temperature/DOM if fiber, speed/FEC settings, and switch hardware details before deciding to swap modules or permanently relocate the port.

### Scenario E — Link Up, Zero FCS Errors, Yet DNS/TCP Fails

**Symptom:** A host has a 1 Gbit/s Ethernet link with zero flaps/CRC, yet cannot open internal applications.

**Sample data:** The host receives no DHCP IP; the switch shows the port assigned to the guest VLAN instead of the corporate VLAN. Policy review confirms the port is misconfigured for the required access.

**Assessment:** **The physical link is normal within measurement scope**; the fault lies in upper-layer network policy/config. There is no basis to blame NIC, driver, or firmware solely from an application "network down" alert.

## 12. Practice Exercises: Designing Distinguishing Tests

### Exercise 1 — Reading Both Ends' Metrics

Given hypothetical 10-minute metrics:

| Measurement | Host | Switch Port |
| --- | --- | --- |
| Link flaps | 8 times | 8 times |
| RX CRC/FCS | 0 | 240 |
| Link speed | 1000 Mbit/s | 1000 Mbit/s |
| Duplex | Full | Full |
| Driver log | No resets | Not applicable |

**Question:** Can you conclude the switch port is faulty? What should you check first?

**Hint:** Not yet. A switch receiving corrupted frames could reflect cabling, connectors, NIC transmitter, switch receiver, or optics. Capture baseline and counter deltas, verify the exact port, inspect cabling/optics safely, swap a known-good cable keeping host/port constant, then test an equivalent port. Inspect flap logs at matching timestamps and mechanical contact conditions.

### Exercise 2 — Separating Hardware from Software

A Linux host uses NIC model X, firmware F, driver D1. After a kernel update, TX timeouts climb under 40 Gbit/s load. On a test host with the same model, firmware F, and supported driver D0, zero errors occur. Neither link shows CRC/FCS, and link stays stable.

**Question:** Where does suspicion lean? What evidence is needed before changing production?

**Hint:** Prioritize investigating **driver/OS/firmware compatibility with the workload and offload features**; do not yet declare NIC hardware flawless or driver D1 universally broken. Gather kernel logs, driver/firmware versions, compare host configs, IRQ/CPU/queues, and support matrices; reproduce with the same load profile in validation. If rolling back or updating, follow an approved maintenance window.

### Exercise 3 — Choosing an Isolation Strategy

Three scenarios:

1. Only one laptop fails to show an Ethernet adapter in the OS after an OS build update.
2. Dozens of hosts on the same switch lose connectivity whenever the fiber uplink flaps.
3. Only internal DNS fails to resolve; Ethernet link is steady, IP and gateway are valid, and TCP to some external IPs succeeds.

**Approach:** (1) Prioritize PnP/driver loading, bus, and firmware/NIC; (2) focus on uplink, optics, switch logs/counters, and both ends' boundaries; (3) pivot to DNS/VPN/resolver troubleshooting, avoiding unnecessary NIC and cable swaps just because apps report errors.

### Exercise 4 — Writing a Handover-Ready Investigation Ticket

Use this template for an authorized inspection:

~~~text
Incident ID, impact, and scope:
Time window (time zone), frequency:
Host / NIC model / interface / authorized MAC:
OS / kernel or Windows build / driver version / firmware version:
Switch / port name / media / patch panel path:
Link admin/oper, speed, duplex, autoneg, FEC:
Host logs and device status:
Host counters at t1, t2; delta:
Switch counters at t1, t2; delta:
Link-flap events and timestamps on both ends:
Media type, optical DOM (if any), test conditions:
Controls (device, cable, port, load, duration):
Variable changed and outcome:
IP/DNS/TCP/TLS/HTTP metrics if needed:
Directly observed facts:
NIC / driver / firmware / port / media hypotheses:
Refuted hypotheses and why:
Unverified items and next distinguishing test:
Owner, authorized change plan:
Post-fix re-measurement results and monitoring duration:
~~~

**Passing criteria:** The recipient can immediately see whether link is down or up, which counters grew **during the failure**, whether driver and switch messages aligned in time, which single-variable test ran, and how far that evidence supports the conclusion. Explicitly note when access limits prevent proving root cause.

## 13. Mistakes to Avoid

| Hasty Conclusion | Why Evidence Is Insufficient | Proper Interpretation |
| --- | --- | --- |
| "Switch reports CRC, so the switch is faulty." | The switch detects corrupted frames; the cause could be media or NIC | Check RX/TX direction, counters on both ends, controlled media/port/NIC tests |
| "Card appears in Device Manager, so hardware is definitely fine." | Card can enumerate while PHY or DMA fails | Combine link state, counters, logs, and control host/NIC tests |
| "A newer driver always fixes bugs." | Newer versions may lack firmware/OS compatibility | Check support matrices, release notes, and standardized tests |
| "Old firmware is definitely the cause." | Version is configuration data, not proof of failure mechanism | Cross-check known issues, logs, workload, and supported combinations |
| "1000Mb/s full-duplex means the network is healthy." | Link up proves signal negotiation, not VLAN/DNS/TCP | Inspect frame errors, drops, IP, and service protocols |
| "If a NIC resets, the NIC hardware is broken." | Drivers may self-reset to recover from software/firmware faults | Inspect reset logs, bus, driver, firmware, and reproduction |
| "If a port is down, just re-enable it." | May be down due to security, STP/err-disable, or physical fault | Check disable reason and policy before acting |

## 14. Rules for Stating Conclusions and Post-Fix Verification

You can use three tiers:

- **Observed:** "Over 5 minutes, the switch port gained 180 RX FCS errors alongside 6 link flaps."
- **Plausible hypothesis:** "Path quality from host to switch port is degraded; need to separate cable, NIC transmitter, and switch receiver."
- **Verified:** "In an identically configured test environment, errors reproduced with the old cable across two ports and disappeared with two verified cables; cable certifier confirmed a wire-pair fault."

Once a hypothesis is strong enough and a change is approved, **re-measure using the exact recorded test**: link state, speed, monitoring duration, error deltas, log timestamps, throughput, and application impact. One minute of stable link does not prove a fault that used to occur every few hours is gone; align verification duration with symptom cadence and impact.

**Key takeaway:** Separating NIC, driver, firmware, and switch port issues is a **cause-isolation** problem. NIC/driver/firmware reside on the host side yet have distinct indicators and tests; the switch port terminates the opposite end of the same link; cabling and optics sit between them and can mimic device faults. The reliable approach is capturing synchronized measurements at both ends, comparing counter deltas, checking logs, changing one variable against a control, and concluding only as far as the data proves.
