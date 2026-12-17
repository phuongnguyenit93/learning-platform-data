# Identifying Signal Loss, Faulty Cables, Damaged Connectors, and Inactive Ports

## Learning Objectives

In the **Physical Layer** chapter of the **NETWORK_TROUBLESHOOTING** module, effective troubleshooting begins by verifying whether the device has actually established a **physical link**. If a port has no signal, changing DNS, modifying routes, or increasing HTTP timeouts will not fix the root cause. Conversely, if the physical link is active, you should not conclude "bad cable" simply because an application is unreachable.

After completing this lesson, you will be able to:

- Distinguish between **signal loss**, **administratively disabled ports**, **ports disabled by protection mechanisms**, **flapping links**, and **links that are up with transmission errors**.
- Systematically inspect copper cables, RJ45/8P8C connectors, patch panels, fiber optic cables, optical connectors, SFP/SFP+/QSFP modules, and device ports.
- Use interface status, state-change logs, speed/duplex, error counters, optical parameters, and baseline/comparison tests to narrow down the cause.
- Choose low-impact verification methods and preserve evidence before unplugging cables, changing ports, swapping modules, or altering configurations.
- Write clearly scoped conclusions that distinguish what has been **measured** from unproven hypotheses.

> **Operational Principle:** Identify both ends of the link accurately, read the status and logs on both sides first, and only then swap a single component in a controlled manner. A single "re-plugging it brought it up" only proves that the state changed; it does not confirm that the cable or connector was the root cause.

## 1. Where Does the Physical Link Sit in Network Troubleshooting?

Diagram illustrating a wired Ethernet connection:

~~~text
Workstation / Server                  Switch A
+----------------+                   +----------------+
| NIC / Ethernet |--- patch cord ----| Port Gi1/0/12  |
+----------------+       |           +----------------+
                         |
                  [wall jack / patch panel]
                         |
                  [in-wall cable / horizontal trunk]
                         |
                 All segments must match
                 in cable type, length,
                 connectors, and standards
~~~

In fiber optic networks, copper cabling and RJ45 connectors are replaced with optical transceivers, fiber strands, and compatible connectors. The transmitting side of one device must connect to the receiving side appropriate for the module technology; some duplex optical standards require proper TX/RX pairing, whereas BiDi technology uses dedicated paired wavelengths.

**Physical link up** generally means the PHYs on both ends have detected sufficient conditions to establish a link signal under the technology in use. It **does not guarantee**:

- Correct IP address, gateway, DNS, or routing.
- That VLAN, STP, LACP, ACLs, security policies, or Layer 2/3 allow traffic.
- Successful TCP/TLS/HTTP connections or a healthy application service.
- Zero packet loss or transmission errors even though the link state is `UP`.

Conversely, when a port has no carrier, you must distinguish **physical causes** from **administrative state or port protection**. The same "down" label can come from multiple mechanisms.

### 1.1. Commonly Confused States

| Observed State | Appropriate Interpretation | Required Verification Step |
| --- | --- | --- |
| **Administratively down / disabled** | The port is disabled by configuration or administration. | Check configuration and reason; do not run `no shutdown` or Enable without authorization. |
| **Down / no carrier / notconnect** | No active link is currently detected by the device. | Check the remote end, cabling, connectors, speed/module, and logs. |
| **Err-disabled / disabled by protection** | The device proactively disabled the port via a protection mechanism; causes vary by platform. | Read logs and the reason (e.g., BPDU Guard, port security, link-flap, UDLD). |
| **Up / connected** | The PHY or link path is currently active at the time of measurement. | If traffic fails, check error counters, VLAN/STP, IP/TCP/TLS/HTTP. |
| **Up but repeatedly toggling up/down (link flap)** | Unstable connection path or one end is repeatedly reinitializing. | Check timestamps on both ends, power supply, cabling, module, device, and logs. |
| **Link up, line protocol down** | State depends on OS, platform, and Layer 2 protocol. | Check the corresponding configuration and protocol; do not immediately blame a faulty cable. |

On Linux, an interface's `UP` administrative state flag and the `LOWER_UP` carrier flag are two separate signals. On network devices, "interface up" and "line protocol up" may also appear as separate fields. Read the exact meaning provided by the **platform and driver**.

## 2. Recognizing Physical Symptoms Before Taking Action

Record the state **at the time of the failure**, avoiding unplugging cables or restarting devices before making observations:

| Symptom | Possibilities to Check | Why You Cannot Conclude Immediately |
| --- | --- | --- |
| Port Link LED is off | Port shut down, remote end powered off, damaged cable/connector, faulty or incompatible module | LEDs may be disabled by design, power-saving features, or certain hardware faults |
| Blinking LED | May indicate traffic or status depending on device design | Color/blink meanings depend on model; do not infer speed or quality by eye |
| Link flaps when cable is moved | Internal cable break, loose RJ45 plug, poor wall jack/patch panel contact | Could also be a faulty port/module; requires comparison testing and logs |
| Link operates at 100 Mb/s instead of 1 Gb/s | Auto-negotiation, NIC/switch capability, cabling/termination, speed-limit config | Do not assume a broken wire pair; the remote device may only support 100 Mb/s |
| Link up but `CRC/FCS errors` increasing | Signal noise, cable/connector, module, PHY, or a fault on one segment | Counter types vary by device; inspect increment rate and the receiving side |
| Optical port lacks valid Rx power | No incoming light, wrong fiber/polarity/wavelength, faulty transceiver, or module cannot read DOM | `N/A` may mean the platform lacks measurement support; low values do not pinpoint the faulty part |
| PoE port not powering device | PoE power supply, switch budget, power class, cable/connector, powered device | PoE and Ethernet data link can exhibit different symptoms; inspect PoE status |

**Physical inspection does not mean immediately touching cables.** First identify the exact port and both cable ends via diagrams, labels, MAC/LLDP (if available), switch configuration, and the administrator. LLDP/CDP may be disabled or show stale data; patch panel labels can also be wrong. Only intervene after verifying the impact path and authorization.

### 2.1. Copper Cabling and RJ45

Visual checks **without unplugging cables**:

- Cables stretched tightly, bent or twisted excessively, crushed under heavy objects, routed near electrical noise sources, or showing moisture or jacket damage.
- RJ45/8P8C connectors with broken retention clips, not seated flush, cracked plastic, or loose latches; loose wall jacks and patch panels.
- Whether the connectors and termination system match the cable category, conductor type, standard, and workmanship quality.
- Whether the patch cord, keystone/wall jack, permanent horizontal cable, and patch panel are all accounted for in the failing path.

**You cannot verify all wire pairs simply by looking from the outside.** Some 100BASE-TX links use two wire pairs, whereas 1000BASE-T uses four pairs; a fault in one pair can prevent Gigabit operation or cause abnormal negotiation/behavior depending on the hardware. However, falling back to 100 Mb/s does not always happen. Use an appropriate cable tester/certifier or TDR diagnostics to check electrical continuity, pinout, length, and fault location.

For typical twisted-pair Ethernet such as 1000BASE-T, the common copper channel limit is **100 m** under standard-compliant configurations. Do not apply this number arbitrarily to all cable types and speeds: 10GBASE-T or high-power PoE requires checking the specific cable category, temperature, cable bundling, design, and standard.

### 2.2. Fiber Optic Cables, Modules, and Connectors

Items to verify:

- Module type and transmission standard: for example, **SR** with multimode fiber and **LR** with single-mode fiber in their respective 10GbE configurations. Do not mix modules simply because the physical connector fits.
- Wavelength, speed, connector type, fiber type, reach, DOM/DDM support, and the device's transceiver compatibility list.
- TX/RX fiber mapping, fiber pairs on the patch panel, path through the ODF, and adapters.
- Whether the port/module is accepted, enabled, and operational by the system or flagged with unsupported/transceiver fault warnings.
- Transmit power (**Tx**) and receive power (**Rx**) measured in dBm, compared against the **thresholds for that exact module type**.

Dirty, unseated, or scratched optical connectors increase attenuation, yet **low Rx power alone does not prove a dirty connector**: it could be a fiber path fault, remote end not transmitting, wrong wavelength, swapped TX/RX strands, or a faulty module. If DOM readings are unavailable, use an optical power meter or OTDR operated by trained personnel following proper procedures.

**Optical safety:** Never look directly into a fiber endface or optical transceiver port, even if no light is visible; many infrared light sources are invisible. Do not use a fiber inspection scope without isolating light sources and following safety procedures. Disconnecting, cleaning, and reconnecting optical connectors must be performed by qualified personnel using appropriate tools.

## 3. Reading Port Status at Both Ends Without Changing Configuration

The following commands are **read-only status checks**. Interface names are examples only; substitute the real interface name after confirming the topology. Some commands depend on OS, version, and device model.

### 3.1. Linux: NIC, Carrier, Negotiated Speed, and Logs

~~~bash
# Example interface enp3s0; read-only commands, do not enable/disable the interface
ip -br link show dev enp3s0
ip -s link show dev enp3s0

# ethtool may require installation and appropriate privileges
ethtool enp3s0
ethtool -S enp3s0

# View kernel messages near the failure window; avoid exporting sensitive logs
journalctl -k --since "2026-12-08 02:00:00 UTC" --until "2026-12-08 02:30:00 UTC"
~~~

Key fields to read: `LOWER_UP` vs. `NO-CARRIER` (if exposed by the driver), `Link detected`, speed/duplex/auto-negotiation, carrier transition count, RX/TX errors, CRC/FCS, and messages such as link down/up. `ip -s link` displays general counters; `ethtool -S` uses driver-specific counter names, so check their definitions before drawing conclusions.

Do not run `ip link set ... up`, `ethtool -s`, or change speed/duplex while gathering evidence: those commands alter state and may erase symptoms.

### 3.2. Windows: Adapter Status and NIC Statistics

~~~powershell
# Read adapters, status, and reported speed
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed

# Read a specific adapter and network statistics
Get-NetAdapter -Name "Ethernet" | Format-List Name, Status, LinkSpeed, MediaConnectionState
Get-NetAdapterStatistics -Name "Ethernet"

# Record the UTC timestamp corresponding to the output
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
~~~

`Disconnected` differs from `Disabled`: the former usually indicates lack of connectivity, whereas the latter means the adapter is disabled. Field names or hardware counters may vary by driver. If you need to inspect state-change events, check Windows Event Viewer under System/NIC driver logs by timestamp without toggling the adapter before having a controlled plan.

### 3.3. Managed Switch: Status, Logs, Counters, and Modules

Examples in **Cisco IOS-style syntax**; command names, output, and support vary by model/OS:

~~~text
show interfaces status
show interfaces gigabitEthernet1/0/12
show interfaces gigabitEthernet1/0/12 counters errors
show running-config interface gigabitEthernet1/0/12
show logging
~~~

For optical interfaces on certain Cisco platforms, the DOM reading command may be:

~~~text
show interfaces transceiver detail
~~~

Some models require different interface names or syntax; consult the device documentation before running commands. The goal is to record:

- **Administrative state**, **operational state**, err-disabled state, and the reason if present.
- Negotiated speed/duplex; auto-negotiation status; media/transceiver type.
- Timestamp of link state changes, last reboot of both ends, and whether counters are incrementing.
- Counters such as CRC, FCS, alignment, symbol, input errors, discards/drops, and carrier changes, depending on platform.
- Current interface configuration and related policy logs; preserve them before making any changes.

Do not conclude "bad cable" solely from `input errors`: this field may aggregate multiple error types. `discards` can result from congestion/queuing rather than signal issues. Take **two counter snapshots separated by a short interval** appropriate to the situation to confirm whether errors are actively increasing, and remember counters can reset upon device reboot, interface reset, or driver reinitialization.

## 4. Decision Flow: Identifying What Is Missing

~~~text
Application loses connectivity / port reports error
               |
               v
Are both cable ends and timestamps accurately identified?
     | No -> Verify labels, topology, device/port, logs
     | Yes
     v
Is the near end shutdown/disabled/err-disabled?
     | Yes -> Read reason from config/logs, follow procedure;
     |        do not yet assume a broken cable
     | No
     v
Do both near and far ends have physical link?
     | Both down -> Check power, port, cable, connector,
     |              module, standard, and signal
     | States differ -> Check timestamps, driver,
     |                  unidirectional link, intermediate devices
     | Both up
     v
Are there flaps, abnormal speed, or increasing PHY/CRC counters?
     | Yes -> Isolate physical link quality across both ends
     | No
     v
Move to checking VLAN/STP/LACP, IP/route, DNS, TCP/TLS/HTTP;
do not replace cables without evidence
~~~

Some paths traversing media converters, patch panels, or intermediate devices can cause the two ends to display different states. With fiber optics, attenuation in one transmission direction can produce asymmetric connectivity or unidirectional failure; inspect optical Rx on **both sides** and the logs of relevant devices.

### 4.1. Is the Port Disabled by Config or Loss of Signal?

Suppose the switch reports:

~~~text
Gi1/0/12  administratively down
~~~

**Observation:** The port is disabled by configuration/administration. **Do not conclude:** the port's cable is cut. Check configuration, change history, security isolation intent, and port ownership. Only enable the port after confirming it is a valid action; mistakenly enabling an isolated port can create a loop, violate network segmentation, or bring a faulty device back online.

If the switch reports `err-disabled`, inspect the **reason**. A protection mechanism may require resolving the trigger condition before re-enabling; repeatedly re-enabling will only repeat the incident.

### 4.2. Port Is Not Shut Down, Yet Has No Link

Linux example:

~~~text
enp3s0  DOWN  ... NO-CARRIER
ethtool enp3s0:
  Link detected: no
~~~

This is an **illustrative example**; actual output varies across tools and drivers. Possible hypotheses include: damaged cable/connector, remote end powered off or port shut down, incompatible module, physical NIC/switch port fault, or cable plugged into the wrong port.

Low-impact steps: identify both ends; check the corresponding switch port, log history, and device power; only then decide on cable/port swap tests.

### 4.3. Link Is Up, Yet Service Access Still Fails

If both ends report link `UP`, speed matches expectations, and there are no significantly increasing physical errors, proceed to inspect VLAN, STP blocking, port security, LACP, IP address/subnet/gateway, ARP/ND, DNS, firewall, TCP, TLS, and HTTP according to symptoms.

**STP blocking** can keep the physical link up while blocking forwarding; LACP failing to include a port in a bundle or a wrong VLAN can do the same. Replacing the cable typically does not resolve these mechanisms.

## 5. Procedure for Troubleshooting Copper Cables and Connectors While Preserving Evidence

### Step 1 — Capture Initial State

Take photos of LEDs if helpful; more importantly, capture logs/counters/operational state from **both ends** with UTC timestamps. Record the speed when up, flap count, `CRC/FCS`, addresses/ports, VLAN, port security, and which patch panels the cable traverses.

### Step 2 — Inspect the Cabling Path and Power

Visually inspect cables and connectors for kinks, tension, broken clips, crooked plugs, or mechanical stress on the port. Confirm the remote device has power, the NIC/port is enabled, and link LEDs behave per the model manual. **Do not unplug a cable just to look when the affected traffic is unknown.**

### Step 3 — Compare Against a Known-Good Path

A similar port of the same model, speed, and path that is operating properly can serve as a control. However, an "unused" switch port may belong to a different VLAN or be disabled by policy: verify **equivalent configuration** before comparing.

### Step 4 — Test One Component at a Time When Authorized

Once a maintenance window and rollback plan are prepared:

1. Record the configuration, port, MAC, counters, and timestamp before making changes.
2. Replace **a single patch cord** with a verified good cable of the correct standard and length; keep both ports, speed, and configuration unchanged.
3. Measure link status, speed, and errors over a defined observation window; test safe read-only traffic.
4. If needed, test an **equivalent port** with verified policy/VLAN/PoE/config; never change cable, port, and module simultaneously.
5. If the issue persists, use an appropriate cable tester or device TDR to identify pair status, short/open, split pair, or approximate distance to the fault. Check whether the TDR tool disrupts the link on that model before running it.

**Reasoning:** If replacing patch cord A with patch cord B keeps the link stable across multiple observation intervals, the hypothesis that patch cord A has an issue is strengthened. For stronger confirmation, test A with an appropriate meter offline; you do not need to plug A back into a critical production system just to reproduce the fault.

**Avoid:** Forcing speed/duplex just to "bring the link up" without knowing what both ends support. For copper Gigabit Ethernet, auto-negotiation and wire pair conditions are critical; forcing an invalid setting can drop the link or degrade quality.

## 6. Procedure for Troubleshooting Fiber Optics, SFPs, and Connectors

### Step 1 — Check Module Inventory and Status

Record the modules installed at both ends, fiber type, speed, wavelength, SR/LR/BiDi/DAC/AOC standard if applicable, reach, firmware, and module recognition status. Check logs for `transceiver not supported`, port errors, admin state, and remote end status.

### Step 2 — Collect Optical Readings at Both Ends

Example of **hypothetical** DOM readings:

| Measurement Point | Tx Power | Rx Power | What to Notice |
| --- | ---: | ---: | --- |
| Switch A | -2.0 dBm | -18.5 dBm | Compare Rx against module A's official thresholds; may be near or below the threshold if disallowed by the module spec |
| Switch B | -2.3 dBm | -3.0 dBm | Compare against module B's specifications and watch variation over time |

There is no single fixed dBm threshold applicable to all transceivers. An Rx power of **-18.5 dBm** may be too low for one module, but evaluation must be based on the datasheet, speed, standard, and manufacturer-published alarm thresholds. Switch A's Tx reading does not directly measure the power **arriving at** B; path loss must be determined by measurement and can include measurement tolerance.

**Caution:** `N/A`, 0, or frozen readings may be caused by lack of DOM support, missing driver data, or invalid values; do not rely on such values alone to conclude there is no light.

### Step 3 — Cross-Check the Optical Path and Failure Modes

- **No Rx on one side:** Verify whether the remote end is transmitting, TX/RX fiber polarity is correct, patch panel routing is accurate, and modules match in wavelength and technology.
- **Low / fluctuating Rx:** Check attenuation, dirty connectors, splices/adapters, bent fiber, and module quality. Do not clean or unplug fibers without authorization.
- **Rx present but link stays down:** Check standard, speed, FEC if required by the technology, port configuration, and module alerts. Sufficient optical power **does not prove** the signal payload is decoded properly.
- **Link flaps coincide with mechanical vibration:** Hypothesize a loose connector or bent fiber, but corroborate with logs and low-impact scheduled tests.

If an optical power meter or OTDR is required, it must be used by qualified personnel on a properly isolated span following procedure. An OTDR can help locate attenuation or reflections, but interpreting results requires knowing fiber type, test wavelength, test direction, launch/receive fibers, and span topology; never "shoot an OTDR" into an active production span unless tools and procedures explicitly permit it.

## 7. Error Counters: What They Show and What Cannot Yet Be Concluded

Interface counters are most useful when observing the **rate of increase over time** under comparable load and at the same measurement point:

| Counter Group / Event | Common Meaning | Interpretation Limitations |
| --- | --- | --- |
| `CRC` / `FCS errors` | Received frames failed the FCS check; may relate to signal/noise/PHY | Does not pinpoint which cable, connector, transceiver, or remote component failed |
| `symbol/PCS errors` | Decoding/symbol errors at the physical or coding sublayer depending on technology | Names and counting rules are hardware-specific; consult NIC/switch documentation |
| `alignment errors` | Frame/reception error recorded by the device | Does not carry the same meaning across all speeds and devices |
| `carrier transitions` / link flaps | Frequency of link state changes | Could be remote reboots, power cycling, policy, or cabling |
| `input errors` | Aggregate input error bucket depending on platform | Insufficient to blame physical layer alone; inspect granular counters |
| `drops/discards` | Dropped frames/packets | May result from congestion, buffers, policy, or QoS; not synonymous with a bad cable |
| `late collisions` | May indicate an anomaly in legacy half-duplex Ethernet | Not a general metric for modern full-duplex links |

Illustrative example of reading a switch twice 60 seconds apart (when polling adds negligible load):

~~~text
Port Gi1/0/12, 1000 Mb/s, full-duplex, link UP
02:00:00 UTC — FCS errors: 1,250; RX packets: 3,000,000
02:01:00 UTC — FCS errors: 1,475; RX packets: 3,100,000
Delta: +225 FCS errors over 100,000 additional RX packets
~~~

**Observation:** FCS errors are actively increasing within a one-minute window; they are not merely leftover errors from last week. **Hypothesis:** There is an issue on the receive signal path, such as cable/connector/PHY or the remote transmitter. **Not yet concluded:** That patch cord A is definitely faulty. Continue checking the opposite end over the same time window, link-flap logs, speed/duplex, and a controlled cable test.

Counters observed across a reboot or interface driver reload may lose continuity; record whether counters were reset. Error percentages should be calculated over an adequate sample and take traffic volume into account rather than citing absolute error counts alone.

## 8. Real-World Scenarios and Isolation Steps

### Scenario A — Workstation Loses Network, LED Is Dark

**Symptom:** An employee reports "complete network loss" after moving desks. Windows reports the adapter as `Disconnected`; the switch shows `notconnect`.

**Observation:** No active link at either measurement point during inspection. It is unknown whether the cable is patched into the wrong patch panel port, the patch cord clip is broken, the port is inactive, or the remote end is disconnected.

**Procedure:**

1. Verify the exact wall jack, switch port, patch panel mapping, and workstation power.
2. Record port status, logs, and configuration; do not modify VLAN/DNS before establishing link.
3. Inspect both cable ends, labels, and plugs; if authorized, swap in one verified good patch cord while keeping the same port.
4. Re-check link/speed and run an IP test once link is up; if it does not come up, test the permanent horizontal cable/patch panel with a cable tester.

**Sample conclusion:** "Port Gi1/0/12 and NIC A had no carrier at 09:10. After replacing a patch cord with a broken latch with a verified cord, both ends came up at 1 Gb/s with no flaps recorded over 15 minutes. The old patch cord needs offline testing to confirm a physical fault." Do not generalize that all office network outages are caused by cables.

### Scenario B — Link Comes Up at 100 Mb/s Instead of 1 Gb/s

**Context:** Both ends support 1000BASE-T and normally run at 1 Gb/s; today the link reports only 100 Mb/s.

**Competing hypotheses:** Fault in one or more wire pairs, replacement with a substandard patch cord, port configured with a 100 Mb/s limit, intermediate device supporting only 100 Mb/s, or auto-negotiation incompatibility.

**Inspection priority:** Record speed and auto-negotiation at both ends; check topology for any intermediate switch/media converter; compare against the baseline healthy configuration; test cabling with a cable tester/TDR if necessary. Achieving only 100 Mb/s **does not confirm** that pairs 4–5 or 7–8 are open; a cable certification tool provides concrete electrical measurements.

### Scenario C — Unidirectional Optical Link with Low Rx

**Context:** Switch A sees Rx below the warning threshold for its specific module, while switch B sees normal Rx; the link is flapping.

**Evidence-based interpretation:** The **transmit path from B to A** or the receive side at A should be inspected first. Possibilities include B's transmitter module, fiber/connector attenuation in the B→A direction, A's receiver, or compatibility issues; do not assume A's connector is dirty.

**Further evidence:** Link-flap logs with timestamps, module IDs/wavelengths, DOM from both ends, pair mapping, and attenuation measured by an optical technician. If module replacement or connector cleaning is required, perform it in an approved maintenance window, record Rx before and after, and change only one component.

### Scenario D — Link Is Up, Yet HTTPS Application Fails to Open

**Context:** The switch reports link up at 1 Gb/s with no increasing CRC/FCS during the test window; the host cannot reach `https://intra.example.test`.

**Limits of evidence:** The physical link is active at that time; this does not prove the entire network path is healthy, but there is no immediate indication to prioritize cable replacement. Continue checking VLAN/STP, IP/gateway, ARP/ND, DNS, TCP/443, TLS, HTTP, and server logs. A `curl: (6) Could not resolve host` result points to the name-resolution path, not a direct cause from the link LED.

### Scenario E — Port Err-Disabled After Plugging in a New Device

**Context:** The user sees no active LED, and the switch reports the port as `err-disabled` with logs showing a protection policy was triggered.

**Explanation:** The port is blocked from transmitting by a protection mechanism; the cable itself may still be electrically sound. Read the reason (such as BPDU Guard or port security) and identify what device was plugged in; do not simply run a recovery command to re-enable it before addressing the behavior that triggered protection. In particular, an unauthorized switch plugged into an access port can cause a loop or topology change when re-enabled.

## 9. Evidence Template and Handover Workflow

A handover record should allow someone else to see how **the exact same link** was measured:

~~~text
Incident ID:
UTC time / incident start time:
Affected service and impact (client, rack, floor, VLAN):
End A: device / interface / admin state / oper state / module:
End B: device / interface / admin state / oper state / module:
Cabling path: patch cord / patch panel / horizontal trunk / ODF / media converter:
Media type: copper (Cat..., estimated length) or fiber (fiber/module/wavelength):
LED / link state / negotiated speed / duplex / PoE state if applicable:
State-change logs and timestamps on both ends:
Counters before: CRC/FCS, symbol, link transitions, RX/TX...
Counters after / delta / duration / traffic load:
Optical Tx/Rx values and thresholds for the exact module (if applicable):
Verbatim error messages, application request ID (if relevant):
L1/L2/L3 observations and power status:
Hypotheses pending verification:
Tests performed (impact, executor, timestamp):
Components changed: before/after, rollback status:
Evaluation criteria / verification results:
Limits of evidence and next steps:
~~~

**Example of a valid conclusion:** "At 02:10 UTC, Switch-A port Gi1/0/12 was admin up, oper down, and remote NIC-B reported no carrier. After checking power at the remote end and replacing one patch cord during an authorized window, both ends brought link up and remained stable; the old patch cord must be tested with a cable tester to pinpoint the fault." This statement communicates the level of certainty; do not confuse "service restored" with "exact root cause proven."

## 10. Practice Exercises and Answers

### Exercise 1 — Does Link Down Always Mean a Broken Cable?

The switch logs `administratively down`, while the user demands replacing the network cable. What do you do first?

**Answer:** Check the configuration and the reason the port was disabled, the change history, and the port owner. This is an administrative state and does not prove cable damage. Do not enable the port without authorization, as it may be isolating a faulty device or a security policy violation.

### Exercise 2 — Distinguishing Link Loss from DNS Failure

On a Linux host, `ethtool enp3s0` reports `Link detected: yes`, speed 1000 Mb/s; `curl` reports "Could not resolve host".

**Answer:** The NIC's physical link is up at the time of measurement. Check the hostname, configured resolver, cache, proxy, how cURL performs name resolution, and DNS connectivity. This result does not justify replacing the cable; nor does it guarantee zero FCS errors, so expand physical checks only if supporting signals such as flaps or increasing counters appear.

### Exercise 3 — Cumulative Error Counters

A switch shows `CRC=8,000` after months of operation. Can you confirm the cable is currently faulty right now?

**Answer:** Not yet. Read two counter snapshots during the symptomatic window, record received frame counts, any counter resets, and link-flap logs to verify whether errors are actively increasing. Only then inspect the cable/connector/module along the receive path.

### Exercise 4 — An Rx Reading of -18 dBm

An optical switch port reports `Rx Power=-18 dBm`. Is that sufficient evidence to declare the module faulty?

**Answer:** No. You must know the module standard/type, alarm thresholds, and normal operating baseline; check Tx at the opposite end, TX/RX fiber strands, span attenuation, and whether DOM telemetry is reliable. Low Rx has multiple causes and requires comparative measurement and proper optical handling authorization.

### Exercise 5 — Choosing the Optimal Sequence

A port just lost link. There are four options: (A) restart the switch; (B) change speed/duplex and force 100 Mb/s; (C) read admin/oper state, logs, counters, and the remote end; (D) unplug all cables on the patch panel and re-plug them.

**Answer:** Choose **C**. Options A/B/D can cause outages, destroy evidence, or introduce new errors. Once the path is verified and you have authorization, test individual components sequentially with a rollback plan.

### Exercise 6 — Analyzing an Intermittent Link

Port A logs link down/up at 10:01, 10:05, and 10:08. End B rebooted at the exact same times due to unstable power. Is it necessarily a fault in the A–B cable?

**Answer:** No. Simultaneous events are **consistent** with the hypothesis that power loss at End B caused the link to drop. Confirm timestamps, power logs, and End B's reboot cycle; monitor the link after power stabilizes. Conduct deeper cable testing only if flaps or other error counters persist, or if additional physical evidence emerges.

## 11. Pre-Conclusion Checklist for Physical-Layer Causes

- [ ] I identified **both exact ends** of the link and intermediate components (patch panel/ODF/media converter).
- [ ] I recorded the timestamp, port, admin state, oper state, link LEDs per model specification, and state-change logs.
- [ ] I distinguished `disabled/err-disabled` from carrier loss or a broken cable.
- [ ] I inspected speed/duplex, auto-negotiation capability, CRC/FCS, symbol errors, flaps, and counter **increment rates**.
- [ ] For copper, I inspected connectors, cabling path, and used a tester/TDR under appropriate conditions if needed.
- [ ] For fiber, I verified module type, wavelength, fiber type, TX/RX, DOM, and **module-specific** thresholds.
- [ ] I did not look into fiber endfaces or disconnect/clean/test active optical spans outside safety procedures.
- [ ] I used low-impact checks before unplugging cables, swapping modules, enabling ports, or changing configuration.
- [ ] If making changes, I changed only one factor at a time and recorded verification and rollback criteria.
- [ ] If the link stays up stably with no evidence of physical failure, I moved to Layer 2/3/4/TLS/HTTP troubleshooting matching the symptoms.
- [ ] I kept **observations**, **hypotheses**, **verified conclusions**, and **recovery actions** clearly separated.

**Lesson takeaway:** Network loss is a symptom, not a diagnosis. Once you know whether the port has link, whether it is enabled or blocked by protection, whether counters are actively increasing, and how the copper/fiber path is connected, you can select the next test at the right layer, preserve evidence, and avoid replacing cables or changing configurations by guesswork.
