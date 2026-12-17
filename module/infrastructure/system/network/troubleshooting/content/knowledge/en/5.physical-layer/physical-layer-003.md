# Checking Link Speed, Duplex, and Auto-Negotiation

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **physical link speed** from **actual throughput** and understand why a link reporting `up` can still perform poorly.
- Correctly read the three states—**speed**, **duplex**, and **auto-negotiation**—on network interface cards and switch ports, and compare both ends of the same link.
- Recognize signs of links negotiating down to lower speeds, **duplex mismatch**, link flaps, signal/cable/connector errors, and counter limitations.
- Collect data on Linux, Windows, and switches, correlate logs with failure timestamps, measure counter deltas, and validate hypotheses one change at a time.
- Produce a handover-ready report for network or hardware teams without changing speed/duplex by guesswork.

This lesson belongs to the **Physical Layer** chapter of the **NETWORK_TROUBLESHOOTING** module. In troubleshooting workflows spanning symptoms through DNS, IP, routing, TCP, TLS, and HTTP, physical-link inspection is an early step whenever link loss, abnormal speed drops, transmission errors, or intermittent connectivity appear. A DNS timeout or TCP retransmission can simply be a *consequence* of a degraded link; however, not every TCP timeout is physical. Evidence is required before assigning root cause.

## 1. Understanding What the Network Card Is Actually Reporting

A typical point-to-point Ethernet connection has two ends:

```text
Server / Workstation                        Switch
NIC (PHY and MAC)      <---- cable ---->    Port (PHY and MAC)
Speed  : 1000 Mb/s                          Speed  : 1000 Mb/s
Duplex : Full                               Duplex : Full
Autoneg: On                                 Autoneg: On
Carrier: Up                                 Link   : Up
```

When diagnosing, do not stop at a single line `Link detected: yes`. You must confirm **which physical port connects to which port**, the configuration on *both ends*, whether the medium is copper or fiber, and whether error counters increase during the incident window.

### 1.1. What Is Link Speed?

**Link speed** is the nominal signaling rate established by the PHY on a link, such as 100 Mb/s, 1 Gb/s, 2.5 Gb/s, or 10 Gb/s. This is not a guaranteed file-transfer rate. Application throughput is lower due to Ethernet/IP/TCP/TLS overhead, packet characteristics, CPU resources, bottlenecks at other layers, and far-end limits.

Examples:

| Evidence | Proper Interpretation |
| --- | --- |
| NIC reports `Speed: 1000Mb/s`. | The physical link is currently reported at 1 Gb/s; Internet bandwidth is unknown. |
| File transfers reach only ~90 Mb/s and both ends report 100 Mb/s link. | The 100 Mb/s link is a prime candidate to investigate; measurement does not yet rule out other limits. |
| NIC reports 1 Gb/s, yet `curl` still times out. | Continue checking loss/errors, routing, firewall, and TCP/TLS/HTTP. |
| 10 Gb/s NIC connected to 1 Gb/s switch port. | Cannot run at 10 Gb/s on that link; actual speed depends on common supported modes and configuration. |
| VM interface reports 10 Gb/s. | May only be a *virtual* link value, not reflecting the hypervisor's physical uplink. |

The speed displayed by tools may appear as `Unknown!` or be unsupported by the driver. Do not infer a broken link from that alone; check the driver, physical port, hypervisor/switch telemetry, and real measurements.

### 1.2. Duplex: Half vs. Full

**Full duplex** permits simultaneous sending and receiving on modern point-to-point links without using CSMA/CD collision detection like legacy half-duplex Ethernet. **Half duplex** is a legacy mode allowing transmission in only one direction at a time on a shared medium and can experience collisions.

| Mode | Characteristics | In Practice |
| --- | --- | --- |
| `Full` | Simultaneous transmit and receive; no valid Ethernet collisions occur in normal full-duplex operation. | Standard mode in modern Ethernet networks. |
| `Half` | Must avoid/resolve medium contention; may record collisions. | Legacy low-speed Ethernet systems; undesirable for modern uplinks. |
| `Unknown` | Driver/API does not provide the information. | Check from another vantage point; do not assume half duplex. |

**Duplex mismatch** occurs when two ends of the same link operate with incompatible duplex settings—for example, one end is forced to `100/full` while the other uses auto-negotiation and falls back to `100/half`. The link may still report `up`, yet exhibit packet loss, slowness under bidirectional load, retransmissions, FCS errors, late collisions on the half-duplex side, or receive errors on the opposite side. These counters **are only indicators** and do not independently prove duplex mismatch.

> A properly functioning full-duplex link has no half-duplex Ethernet collisions. If collision counters appear on a port presumed to be full duplex, verify the exact counter definition, driver, and actual link state; some devices retain historical counts or report non-standard counters.

### 1.3. What Is Auto-Negotiation?

**Auto-negotiation** allows PHYs at both ends to advertise capabilities and select compatible operating parameters according to the media standard. On twisted-pair copper Ethernet, parameters such as speed, duplex, and certain PHY capabilities can be exchanged depending on the standard. From shared capabilities, the devices select an operating mode, typically favoring the highest speed and full duplex.

Distinguish three categories of data:

- **Supported modes**: modes supported by the hardware/driver.
- **Advertised modes**: modes this side actively advertises to the negotiation partner.
- **Link partner advertised modes**: capabilities reported by the remote side, if exposed by the device/driver.
- **Active speed/duplex**: the resulting operating mode. The advertised list **is not** the negotiated result.

For instance, both ends may support 1 Gb/s yet negotiate 100 Mb/s if one side restricts its advertisements, the cable fails to meet requirements, the switch port only supports 100 Mb/s, or a device/PHY fault occurs. You cannot conclude "bad cable" solely from the speed.

In **1000BASE-T**, auto-negotiation also resolves master/slave clocking roles for the PHY. Consequently, on 1 Gb/s copper links, both sides normally must auto-negotiate per standard; the idea of "disabling autoneg to force 1 Gb/s" may be unsupported or prevent the link from coming up. Optical technologies, backplanes, 10 Gb/s and higher, Multi-Gig, and SFP/SFP+ modules exchange or configure capabilities differently: do not apply 10/100BASE-T rules to every port type.

**Practical recommendation:** Keep auto-negotiation enabled per vendor guidelines on both ends, especially on standard copper Ethernet. Use fixed modes only when explicitly required and supported compatibly by both devices, accompanied by a verification and rollback plan.

## 2. Symptoms Suggesting a Link-Level Issue

| Symptom | Data to Inspect | Hypotheses to Separate |
| --- | --- | --- |
| Interface `DOWN`, `NO-CARRIER`, switch `notconnect`. | Admin state, carrier, cable/port, transceiver, power, media type, link up/down logs. | Cable/plug, disabled port, PHY, SFP, device power, optical mode mismatch. |
| Speed running at 100 Mb/s when 1 Gb/s is expected. | Supported/advertised, peer advertised, switch config, cable pairs, speed at both ends. | Port is 100 Mb/s only, damaged cable/wire pair, restricted advertisements, incompatible PHY. |
| 100 Mb/s link, one end `Full`, other end `Half`. | Actual duplex at both ends, autoneg status, rising CRC/collisions under load. | Duplex mismatch; verify configuration rather than changing settings arbitrarily. |
| Link toggling up/down repeatedly (flapping). | Carrier change count, syslog events, switch port logs, power, temperature, cable/SFP. | Poor contact, intermittent signal, optical module, power/PHY, EEE/driver, or port. |
| Rising CRC/FCS errors on receive side. | Counter deltas over the same interval, byte/packet counts, both ends' status, environment. | Signal/cable/transceiver issue, noise, or PHY config; one counter cannot pinpoint the exact failing component. |
| `RX dropped` or `TX dropped` rising without CRC. | Counter type, queue/driver/buffer, congestion, policy, offload, switch drops. | Congestion/buffering/driver or policy; **not automatically** a physical-layer fault. |
| Low throughput despite expected speed/duplex and clean counters. | TCP retransmissions, CPU, disk, RTT, congestion, MTU, application, bidirectional tests. | Bottleneck may lie in IP/TCP/application or other hardware. |

Focus on **counters increasing during reproduction**. A switch running for months may retain historical FCS errors from an old event. A large cumulative total without growth duration and total traffic volume is insufficient to confirm an active fault.

## 3. Measurement Workflow from Broad to Specific

### Step 1 — Record Context and Identify the Exact Port Pair

Record the client/host, interface, IP, switch hostname/port, cable path/IDF/MDF (if known), VLAN/port mode, affected service, failure timestamp, and time zone. Use LLDP or a reliable network diagram if available to verify the peer; inspect physical labels when necessary.

A server with multiple NICs/bonds/LACP may route traffic over a different interface than the one you are inspecting. For VMs, containers, or overlay networks, trace from the virtual interface down to the physical uplink. `eth0` inside a container may not represent the switch link.

Save initial configurations and baseline evidence before unplugging cables or swapping modules. Disconnecting/reconnecting disrupts traffic and can clear the intermittent failure state you need to observe.

### Step 2 — Check Link and Negotiation Parameters on the Host

**Linux**, substituting `enp3s0` with the actual interface:

```bash
date --iso-8601=seconds
ip -br link show dev enp3s0
sudo ethtool enp3s0
```

Abbreviated example of `ethtool`:

```text
Settings for enp3s0:
    Supported link modes:   10baseT/Half 10baseT/Full
                            100baseT/Half 100baseT/Full
                            1000baseT/Full
    Advertised link modes:  10baseT/Full 100baseT/Full
                            1000baseT/Full
    Link partner advertised link modes: 100baseT/Full 1000baseT/Full
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes
```

Interpretation: At runtime, the driver reports link `up` at 1 Gb/s full duplex with auto-negotiation enabled. From this example alone, you cannot conclude there are no cable faults or packet errors under high load. Some drivers may omit `Link partner advertised` or other fields.

Read in order:

1. `Link detected` and `UP/LOWER_UP`: does the link/port have carrier at the time of measurement?
2. `Speed` and `Duplex`: do the current values match expectations and the peer?
3. `Auto-negotiation`: on/off; is the device restricting advertised modes?
4. `Supported/Advertised/Link partner advertised`: why was the expected mode not selected?
5. Compare against the **switch end** and link logs over the same period.

Linux also exposes speed and duplex via sysfs for some drivers, though `ethtool` usually provides a fuller picture. Record `Unknown!` values or unsupported fields explicitly.

**Windows PowerShell**:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetAdapter -Name "Ethernet" | Format-List Name, Status, LinkSpeed, MediaConnectionState
Get-NetAdapterAdvancedProperty -Name "Ethernet"
```

`Get-NetAdapter` shows link speed and status reported by the driver. `Get-NetAdapterAdvancedProperty` lists advanced driver properties; names such as "Speed & Duplex" or "Auto Negotiation" **vary by vendor**, may not exist, or may not reflect the active negotiated state. Pair this with vendor NIC utilities and switch-side status when verifying.

On the switch, exact syntax depends on Cisco/Arista/Juniper/HPE/MikroTik or other vendors. The questions to answer using commands equivalent to `show interface status` / `show interface detail` are:

- Is the port **administratively down**, operationally down, or up?
- Is the medium copper, fiber, or DAC; what are supported/configured/operational speed, duplex, and autoneg?
- Which physical NIC is attached; are link transitions/flaps logged?
- Input/output counters: how are FCS/CRC, alignment errors, collisions, late collisions, drops, pause frames, and PHY/FEC errors (if present) changing?
- Are there port policies, transceiver alerts, port protection, power/PoE issues, or recent configuration changes?

Do not copy one vendor's configuration template onto another: commands and counter meanings may differ.

### Step 3 — Measure Error Counters at Both Ends Over Time

**Linux**:

```bash
date --iso-8601=seconds
ip -s link show dev enp3s0
sudo ethtool -S enp3s0
```

Wait for legitimate traffic or controlled reproduction, then run the **same commands** with timestamps. `ethtool -S` returns NIC/driver-provided statistics whose names are unstandardized; do not assume every host provides `rx_crc_errors`, `rx_fcs_errors`, `link_down_events`, or `tx_late_collisions`. If the host lacks counters, document that limitation and observe from the switch.

**Windows PowerShell**:

```powershell
Get-Date -Format o
Get-NetAdapterStatistics -Name "Ethernet"
```

Windows statistics also depend on the driver and may only show aggregate packets/errors. For PHY-level diagnosis, prioritize switch port counters and NIC vendor diagnostic tools.

Example of two switch port counter snapshots over 5 minutes:

| Counter | 10:00:00 | 10:05:00 | Delta |
| --- | ---: | ---: | ---: |
| RX packets | 1,200,000 | 1,650,000 | +450,000 |
| RX FCS/CRC errors | 120 | 870 | +750 |
| Link transitions | 4 | 6 | +2 |
| RX dropped | 11 | 11 | 0 |

Here, CRC increased by **750 errors over 450,000 received packets** (~0.167% if counter definitions align), accompanied by two link transitions. Inspect the cable, connectors, module, PHY, logs, and remote port specifically for the 10:00–10:05 window. From these numbers alone, you cannot tell whether the cable or one of the ports is at fault.

**Reference formula**:

```text
delta_errors = errors_t2 - errors_t1
delta_rx_packets = packets_t2 - packets_t1
observed_error_ratio = delta_errors / delta_rx_packets
```

Calculate this only when counters did not reset/wrap, share consistent definitions, and traffic flowed during the interval. Different devices count errored frames vs. total RX packets differently; the ratio is directional only. Also record uptime and counter reset events to avoid negative deltas or mismatched intervals.

### Step 4 — Check Hardware and Environmental Causes by Medium

**For twisted-pair copper (10/100/1000BASE-T and applicable variants):**

- Verify proper cable/connector category for the speed and span length, seated RJ45 plugs, no sharp bends or pinching, and accurate patch panel/jack pair termination.
- 1000BASE-T requires all four wire pairs to function properly; faults on one pair can cause the link to come up at only 100 Mb/s or drop entirely. **This is a hypothesis**, not direct proof from a 100 Mb/s speed reading.
- Use a cable tester or TDR if supported by the device and authorized. TDR accuracy depends on device, port state, cable length, and cable type; read vendor guidance.
- When safe replacement is permitted, swap **one verified patch cord** before changing other components. Record before/after results and check the switch end too.

**For fiber optics, SFP/SFP+/QSFP, or DAC:**

- Verify both ends match in module type, wavelength, reach, fiber type, connector, encoding/FEC, and speed requirements. Do not assume all optical ports auto-negotiate like copper Ethernet.
- Use transceiver DOM/DDM where supported to inspect **RX optical power**, TX power, temperature, voltage, and alarms against the thresholds of that specific module/device. Do not apply a single dBm threshold across all modules.
- Watch FEC corrected/uncorrected, PCS, block errors, or link flaps on high-speed links when supported. Rising corrected counts can indicate signal quality to monitor; rising uncorrectable errors are more serious, though exact meaning depends on PHY/FEC.
- Inspect optical connectors per safety procedures. **Never look directly into fiber endfaces or optical ports**; only trained personnel should clean and handle modules using approved tools.

**For PoE-powered devices:** Insufficient power or power budget can cause an access point/camera to reboot and flap the link. Check PoE logs and power allocation on the switch instead of checking only speed/duplex. Distinguish power loss at the powered device from PHY negotiation failures.

### Step 5 — Compare Using Single-Variable Testing

Example procedure for a suspected faulty cable:

1. Record baselines on both ends: `100Mb/s Full, autoneg on`, advertised lists, CRC delta, link transitions, and timestamps.
2. Confirm the switch port supports 1 Gb/s and the NIC advertises 1 Gb/s. If the switch only supports 100 Mb/s, there is no reason to blame the cable.
3. Within an authorized swap window, **replace only the patch cord** with a verified cable, keeping NIC, switch port, driver, and configuration unchanged.
4. Re-read speed/duplex/autoneg at both ends; measure CRC delta over a comparable traffic window.
5. If the link comes up at 1 Gb/s and errors drop significantly, the old cable/connector becomes a strong candidate. To confirm definitively, test the cable with a tester or run additional controls; unplugging and re-plugging can also temporarily fix a seating contact.
6. If nothing changes, restore the approved baseline and continue checking port, module, connectors, advertisements, in-wall cabling, or PHY. Never change multiple components simultaneously.

**Do not** disable autoneg, force 100/full, swap drivers, and switch ports all in one test. If behavior improves, you will not know which change mattered; forcing duplex can also introduce a new mismatch.

## 4. Case Analysis: Auto-Negotiating Down to 100 Mb/s

### 4.1. Symptoms

A workstation with a 1 Gb/s NIC accesses internal applications normally, yet large file copies reach only ~80–95 Mb/s. The user assumes "WAN congestion." Measured state:

```text
Client NIC:
  Supported   : 10/100/1000 Mb/s
  Advertised  : 10/100/1000 Mb/s
  Link        : Up
  Active      : 100 Mb/s Full
  Autoneg     : On

Switch port:
  Hardware    : 10/100/1000 Mb/s
  Admin       : Auto
  Operational : 100 Mb/s Full
```

This data shows **the physical link is currently running at 100 Mb/s** even though both ends are capable of 1 Gb/s. It does not reveal why 100 Mb/s was selected.

### 4.2. Sound Investigation

- Confirm the exact switch port connected to the NIC, ensuring it is not passing through a VoIP phone port, docking station, or USB adapter in between.
- Verify whether switch and NIC actually advertise 1000BASE-T at that moment; an intermediate device may only support 100 Mb/s.
- Check CRC/FCS, link flaps, and negotiation logs; correlate events after re-plugging cables or replacing hardware.
- Test cable pairs with an authorized tester/diagnostics, and swap one known-good patch cord in an approved window while keeping everything else unchanged.
- If it remains at 100 Mb/s, check the patch panel/in-wall run, peer port, driver/firmware, and PHY requirements. Verify on both ends.

**Do not jump to conclusions:** "Seeing 100 Mb/s speed always means a bad cable." A 100 Mb/s port, a 100 Mb/s USB adapter, or restricted advertised modes can produce the exact same symptom.

## 5. Case Analysis: Duplex Mismatch and Slow TCP

### 5.1. Symptoms

A legacy 100 Mb/s link runs through older equipment. The server is hard-coded to `100 Mb/s Full`, while the switch is set to `Auto`. Some 10/100 auto-negotiation implementations detect speed via signaling yet cannot determine duplex from a peer with negotiation disabled, causing the auto side to select **Half**. Hypothetical result:

```text
Host NIC       : 100 Mb/s Full, autoneg off
Switch port    : 100 Mb/s Half, autoneg on
Observed       : Link up, poor throughput under bidirectional load
Possible signs : late collisions on Half side; FCS/receive errors or retransmissions
```

Here, a **direct duplex mismatch between both ends** is visible; resolve it with an approved compatible configuration and measure counters afterward. Do not merely enlarge TCP receive buffers or open firewall rules to treat the symptom.

### 5.2. Procedure for Proof and Remediation

1. Record the **actual** configuration and state at both ends, including advertised modes if available.
2. Measure counters over the same load window: collisions/late collisions, CRC/FCS, drops, TCP retransmissions; record timestamps.
3. Verify PHY type and compatible modes supported by both sides. On typical 10/100 links, prefer auto-negotiation on both ends when supported; if fixed mode is mandatory for legacy gear, configure *matching settings on both ends* per vendor documentation.
4. Apply the approved change during a maintenance window with a rollback plan. Afterward, re-verify **speed, duplex, autoneg, and counter deltas**, not merely "link up."
5. Test bidirectional traffic within authorized scope; compare error rates and latency/TCP retransmissions before and after.

**Note:** Examples forcing 100/full must not be copied directly onto 1000BASE-T, Multi-Gig, or optical links. The PHY standard and device capabilities dictate valid configurations.

## 6. Case Analysis: Link at 1 Gb/s Full Yet Still Intermittent

A server reports `1000Mb/s Full`, yet the application occasionally times out, the switch logs repeated `link down/up` events at 15:12–15:15, and CRC climbs rapidly. This suggests **physical stability** is the priority investigation path, even though speed/duplex appear correct at the moment of reading.

Collect:

- Do both ends show link flaps at the same timestamps? Are timestamps normalized to UTC and free of clock skew?
- Which port's FCS/CRC, carrier, PCS/FEC counters, and PHY logs are incrementing? Did the peer reset the link?
- Copper/optical media, temperature, power, driver/firmware, EEE/Power Saving (if used), and any recent cable handling or movement?
- Do errors occur only under high load or while idle as well? If under load, are pause frames/drops rising rather than FCS?
- Is LACP/bonding failover active? One member link can fail while the logical interface remains `up`.

Proceed to replace cables/modules or switch ports per procedure only once correlated evidence exists. If only HTTP timeouts occur while both ends of the link remain steady and counters stay clean, investigating DNS/IP/TCP/TLS/HTTP makes far more sense than randomly swapping cables.

## 7. Common Pitfalls When Interpreting Metrics

### 7.1. Full Duplex Does Not Guarantee Zero Congestion

A `1000Mb/s Full` link can still experience overload, queue drops, microbursts, or congestion on upstream switches/routers. **Proper duplex** only eliminates one type of incompatibility; it does not prove every packet is processed successfully.

### 7.2. CRC/FCS Is Not Always Caused by the Cable

FCS is a frame integrity check. FCS errors at the receiver can involve signal quality, cabling, modules, or transmitting/receiving hardware; PHYs/drivers and intermediate devices record statistics differently. Compare both ends, check growth rate over time, and run an appropriate hardware test before concluding.

### 7.3. Discards/Drops Do Not Equal Physical Faults

Drops can stem from full queues, VLAN/policy rules, buffers, drivers, traffic shaping, or oversubscription. If CRC is clean while `RX dropped` rises, check why packets are discarded at that point and pivot the investigation accordingly.

### 7.4. Collisions Are a Half-Duplex Ethernet Concept

Normal full-duplex switched Ethernet does not use CSMA/CD collision detection. Historical `collisions` counters or non-standard device reporting must be verified. **Late collisions** on half-duplex or duplex-mismatched links are an important clue, yet state on both ends must still be confirmed.

### 7.5. Issues Specific to High-Speed Links

On fiber/DAC and 10/25/40/100 Gb/s links, **FEC** settings/capabilities, modules, cables, DOM, and port standards can matter far more than half/full duplex concepts. Not every speed supports half duplex or the same auto-negotiation handshake; consult PHY capabilities and vendor logs.

### 7.6. LACP/Bonds Have Multiple Physical Links

`bond0` can keep operating when one member goes down or drops to a lower speed. Inspect each member NIC and switch peer, distinguishing aggregate logical bandwidth from per-port speed. Never use bond-level stats to claim all physical paths are healthy.

## 8. Link Inspection Report Template

Store data in a format easily cross-referenced with logs and handed off to other teams. The illustrative example below **does not represent real measurements**:

```yaml
incident_id: NET-20261208-023
symptom: "Slow file copies and intermittent disconnections"
impact: "One workstation on floor 3; verifying other hosts"
time_window:
  from: "2026-12-08T10:00:00+07:00"
  to: "2026-12-08T10:05:00+07:00"
  clock_sync: "not yet verified"
source:
  device: "client-lab-01"
  interface: "enp3s0"
  ip: "192.0.2.10"
  media: "1000BASE-T over copper cabling"
peer:
  device: "access-switch-03"
  port: "Gi1/0/12"
  identity_confirmed_by: "LLDP and cable label"
  administrative_state: "up"
client_link:
  carrier: "up"
  speed_mbps: 100
  duplex: "full"
  autoneg: "on"
  advertised: ["100baseT/Full", "1000baseT/Full"]
switch_link:
  operational_speed_mbps: 100
  operational_duplex: "full"
  autoneg: "on"
  supported_speed_mbps: [10, 100, 1000]
counter_window:
  rx_packets_delta: 450000
  rx_fcs_errors_delta: 750
  link_transitions_delta: 2
hypothesis: "Unstable cable/connector or PHY; exact fault point not yet identified"
tests_done:
  - "Read ethtool on client and switch status at the same timestamp"
  - "Measured 5-minute counter deltas with no configuration changes"
unknowns:
  - "Cable pairs not yet checked with a tester"
  - "Verified good patch cord not yet tested"
next_action: "Verify port and perform controlled cable test during maintenance window"
configuration_changes: "None"
```

Address `192.0.2.10` belongs to documentation-reserved space. In real incidents, attach access-controlled evidence paths, sanitized tool outputs, and the **owner** of the next action. Data covering link speed, FCS errors, and peer identity enables cabling/switch teams to pick up the work without guessing.

## 9. Field Practical Checklist

1. **Scope:** Identify symptoms and blast radius; do not assume all DNS/TCP errors come from cabling.
2. **Identify the peer:** Exact host NIC, switch port, patch panel, media; for VMs/bonds trace to the real physical paths.
3. **Read both ends:** Admin/oper state, speed, duplex, autoneg, supported/advertised modes, and when they changed.
4. **Read time-windowed counters:** CRC/FCS, collisions, late collisions, link transitions, drops, and PHY/FEC where present; inspect *deltas*, not cumulative totals alone.
5. **Check recent changes or environment:** Cables, modules, new hardware, power/PoE, firmware, temperature, transceivers, recent maintenance.
6. **Test one variable:** Swap a patch cord/signal or approved configuration only with authorization and rollback readiness; measure before/after, avoiding bulk changes.
7. **Verify the service:** Link `up` at proper speed/duplex with clean counters *is not enough*; confirm applications and TCP/TLS/HTTP from affected sources work again.
8. **Hand over or close:** Document evidence, unknowns, control test results, recipient details, and next steps.

## 10. Self-Check Exercises

**Scenario A.** The NIC supports 1 Gb/s, the switch supports 1 Gb/s, both are set to `Auto`, yet the active link is `100Mb/s Full`. List three possibilities to check, two data sources to distinguish them, and a single-variable test.

**Suggested answer:** Check advertised modes on NIC/switch, cable/plugs/patch panel, and intermediate PHY/adapters. Read `ethtool` alongside switch port status; if both ends actually advertise 1 Gb/s, swap only the patch cord with a verified cable in an approved window, then re-read speed and counters. Do not force 1 Gb/s arbitrarily.

**Scenario B.** Host port is `100/full autoneg off`, switch is `100/half autoneg on`. During bidirectional transfers, switch late collisions rise and the application slows down.

**Suggested answer:** This is direct evidence of incompatible duplex settings; configure matching modes on both ends per device capabilities using controlled change management. Afterward, verify duplex at both ends, zero new errors, and TCP stability. Do not merely raise HTTP timeouts.

**Scenario C.** Switch reports `10 Gb/s Full` with no rising FCS errors, yet HTTP 503 occurs on a single API endpoint. Should you swap the SFP immediately?

**Suggested answer:** Not yet. No new evidence points to a link fault at that time; inspect HTTP status, request ID, gateway/backend, other client sources, routing, and TCP/TLS. Investigate optics/SFP deeply only if link flaps, abnormal DOM/FEC, port errors, or supporting physical evidence appear.

**Scenario D.** A switch FCS counter reads 20,000, yet does not change over 15 minutes of active traffic; can you conclude a physical fault is ongoing?

**Suggested answer:** No. The counter may be historical. You need time-windowed deltas, traffic volume, and events from the same window; inspect logs, carrier changes, peer counters, and an appropriate test before assigning root cause.

## Key Takeaways

**Link up ≠ healthy link; nominal speed ≠ application throughput; a single error counter ≠ root-cause conclusion.** During troubleshooting, verify both ends of the link, read speed/duplex/autoneg and negotiated capabilities, measure actively increasing errors, and validate each hypothesis with one controlled change. Once the physical layer has sufficient evidence of stability, continue investigating DNS, IP/routing, TCP, TLS, or HTTP instead of swapping hardware by guesswork.
