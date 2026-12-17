# Identifying Layer 2 Loops, Broadcast Storms, and Spanning Tree Changes

On a LAN, users may report intermittent disconnects, failure to obtain DHCP addresses, inability to reach the gateway, or abnormally slow applications even though interfaces still report **up**. One notable group of incidents involves **Layer 2 Ethernet loops**, **broadcast storms**, and **Spanning Tree Protocol (STP) topology changes**. They can appear together, yet they are not synonymous. Concluding “STP is broken” and modifying configuration immediately upon seeing elevated broadcast traffic can widen the outage.

This lesson belongs to the **Local Area Network** chapter of the **NETWORK_TROUBLESHOOTING** module. It trains a structured workflow: determine symptoms and affected VLAN scope, inspect MAC/port data, STP state, interface counters, packets, and logs; then formulate, test, and rule out hypotheses before intervening. Background knowledge of DNS, IP, routing, TCP, TLS, and HTTP helps separate LAN issues from higher-layer faults, while the focus here stays on the **Layer 2 switching boundary**.

## 1. Distinguishing the Three Phenomena

| Phenomenon | Nature | Observable signs | What cannot yet be concluded |
| --- | --- | --- | --- |
| **Layer 2 loop (L2 loop)** | An active closed Ethernet forwarding cycle exists within the same switching domain/VLAN, allowing frames to circulate repeatedly | Duplicate frames, a host's MAC learned across multiple ports repeatedly, rising flooded traffic, overloaded devices | MAC flapping or packet loss alone does not prove where the loop sits |
| **Broadcast storm** | Broadcast frame volume grows high enough to exhaust significant bandwidth, processing capacity, or switching resources | High broadcast packets/s, rising across many ports in the same VLAN, high CPU/queue drops, slow DHCP/ARP | Not every storm comes from a loop; a malfunctioning host or chatty workload can also generate excessive broadcasts |
| **Spanning tree change (topology change)** | STP/RSTP/MSTP detects an event altering the forwarding topology or emits topology-change notifications | Topology change counters climb, logs show port state/role transitions, MAC entries age out/flush rapidly | A topology change can be completely normal during failover; it does not automatically prove a loop |

A loop can trigger broadcast, multicast, and **unknown unicast flooding**, driving up CPU, destabilizing MAC tables, and disrupting services. Conversely, a flapping uplink can trigger many topology changes **without any loop**. Always separate **symptom**, **direct trigger**, and **root cause**.

### Why Are Ethernet Loops Especially Dangerous?

Standard Layer 2 Ethernet frames **have no TTL or hop limit field** like IP packets. Switches flood broadcast frames, unpruned multicast, and unknown-unicast frames out all eligible ports in the same VLAN (other than the ingress port, per switching rules). If the topology forms an active cycle without a blocking control, frame copies can circulate, multiply across branches, churn MAC tables continuously, and saturate links.

Example topology with two physical links between Switch A and Switch B:

~~~text
                  Link 1
            +----------------+
            |                |
        [Switch A]        [Switch B]
            |                |
            +----------------+
                  Link 2

If both links are simultaneously forwarding in the same VLAN
without being coordinated by valid STP or LAG:
=> a Layer 2 loop can exist.
~~~

**Note:** Two parallel cables do not automatically create a loop. With healthy STP, one redundant link stops forwarding for that VLAN/instance; with properly matched LAG/LACP on both ends, member links operate as one logical link. Risk arises when physical cabling, VLANs, LAG modes, or STP domains diverge from the intended topology.

## 2. How Does STP Prevent Loops?

**Spanning Tree Protocol (STP)** builds a loop-free forwarding topology within each applicable domain/instance by exchanging **BPDUs** and deciding which ports forward and which do not. Depending on platform, variants include **STP (802.1D)**, **RSTP (802.1w)**, and **MSTP (802.1s)**; some platforms run an instance per VLAN or per VLAN group. Never assume every vendor uses the same instance count, convergence timing, or command names.

Key concepts to read in output:

- **Root bridge:** the switch elected as the root of a spanning-tree instance. The Bridge ID combines priority and a MAC identifier; the lowest Bridge ID by election rules wins. Always inspect the **actual root for the specific VLAN/instance**, not just the default VLAN's root.
- **Root port:** the port with the best path to the root on a non-root bridge.
- **Designated port:** the port elected to forward for a given network segment.
- **Alternate/backup:** redundant port roles in RSTP, normally non-forwarding. Exact names and display vary by variant and vendor.
- **Port state:** classic STP uses blocking, listening, learning, forwarding, and disabled; RSTP uses discarding, learning, and forwarding. **Role** and **state** are distinct attributes.
- **Topology change:** signals a change in forwarding topology. Classic STP uses TCN messages; RSTP/MSTP carry topology-change flags in BPDUs with different convergence behavior. Correlate change counts with ports and timestamps.

Standard STP BPDUs use link-local multicast destination MAC **`01:80:c2:00:00:00`**. These frames are processed per switch link rather than flooded across bridges like application broadcasts. **Seeing no BPDUs in a packet capture** does not prove a device is not sending BPDUs: SPAN/mirroring, NICs, and OSes often filter or omit control frames.

### What Can STP Changes Do to Traffic?

When a backup path takes over after a primary uplink fails, STP updates port roles/states and topology state. Many switches rapidly age or flush affected MAC entries to re-learn paths, causing **brief unknown-unicast flooding**. That can produce a short spike during convergence, which is **not synonymous** with a sustained broadcast storm.

A single topology change during planned uplink maintenance can be normal. Dozens of changes within minutes—especially tied to one port—point toward **link flapping, BPDU instability, miswired endpoints, or a faulty redundant path**. Gather corroborating evidence instead of looking only at a cumulative TC counter.

## 3. Scope the Symptoms Before Assigning a Cause

| User / system observation | Potential L2 link | Additional checks needed |
| --- | --- | --- |
| Many hosts in the same VLAN fail DHCP; ARP is slow | Broadcast congestion, switch overload, dropped DHCP frames | Capture DHCP/ARP, broadcast pps, DHCP server/snooping, L3 path |
| Same-subnet gateway ping loses packets while interface stays up | Congestion, MAC flapping, port error, or host issue | ARP table, MAC table, interface errors, routes, and CPU load |
| Many MACs continuously jump between two switchports | Possible loop, unintended bridging, or multihomed device | MAC-move logs, cabling map, EtherChannel/MLAG, VLANs, attached devices |
| Sharp rise in broadcast/multicast/unknown-unicast floods | Possible loop or abnormal traffic generator | Per-VLAN/port counters, packet capture, sender source, storm control policy |
| TCN/TC spikes at exact time of failure | STP reacting to topology change | TC source port, link state, root ID, edge/guard configs |
| One HTTP app is slow while LAN pps and CPU are normal | Likely DNS/TLS/HTTP, server, or L3 routing issue | DNS resolution, TCP connect, TLS handshake, HTTP timing, app logs |

**Do not conflate metrics:** broadcast **packets/s (pps)** differs from **bits/s** link utilization. A flood of small frames can overwhelm CPU, ASICs, or queues well before bit utilization hits 100%. Inspect broadcast packets, multicast, unknown unicast, discards, input/output rates, and CPU together.

## 4. Evidence-Based Diagnostic Workflow

### Step 1 — Establish Timeline and Impact Boundaries

Record precisely: which VLANs, switches, ports, and users; starting time; continuous vs. intermittent loss; and whether other VLANs are affected. Synchronize log timezones, note the last known good time, failure onset, and any recent changes such as adding a mini-switch, swapping uplinks, upgrading firmware, editing trunks/LAGs, or deploying bridged VMs.

Example of a well-scoped statement:

> “From 10:12 to 10:18 (UTC+7), 70% of VLAN 120 hosts on the 3rd floor continuously failed to ping the gateway; switch SW-Access-3 saw ingress broadcasts jump from ~400 to 18,000 pps on Gi1/0/12, and logs recorded MAC moves between Gi1/0/11 and Gi1/0/12. VLAN 130 on the same switch showed no similar symptoms.”

This is a **set of observations**, not yet a conclusion that the loop sits inside `Gi1/0/12`. Naming the switch, ports, VLAN, and window allows targeted follow-up checks.

### Step 2 — Check Switch Health and Counter Growth Rates

On switches supporting Cisco-like CLIs, **illustrative read-only** commands include:

~~~text
show interfaces status
show interfaces counters
show interfaces counters errors
show interfaces Gi1/0/12
show logging
~~~

Command syntax and counter types differ across Cisco IOS/IOS-XE, NX-OS, Junos, and other vendors; use equivalents for your hardware. Inspect **ingress/egress broadcasts**, errors, discards, utilization, CPU, link up/down timestamps, and counter growth rates. Never clear counters before recording, as doing so destroys your baseline.

When only **cumulative counters** are available, take two samples separated by a known interval to estimate rate:

\[
\text{broadcast pps}=\frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

For example, if the broadcast counter on the same port and direction rises from 1,200,000 to 1,380,000 over **10 seconds**, the average rate is **18,000 pps**. Watch for counter resets or wraps, and ensure timestamps match. Across a VLAN, avoid summing ingress and egress across multiple ports and calling it unique originated frames.

### Step 3 — Cross-Check MAC Tables and MAC-Move Logs

~~~text
show mac address-table dynamic vlan 120
show mac address-table address 00aa.bbcc.ddee
show logging | include MAC|MOVE|FLAP
~~~

This illustrates Cisco-like syntax rather than a universal standard across vendors. In the same VLAN, if a host's MAC repeatedly alternates between `Gi1/0/11` and `Gi1/0/12` within seconds, investigate the topology behind those two ports.

**MAC flapping is a strong clue, not sufficient proof of a loop.** VM migration, HA failover, NIC teaming, out-of-sync MLAG, or duplicate MACs can also make a switch learn one MAC across multiple ports. Conclusions require cabling diagrams, LAG/port-channel configs, VLANs, and timestamps. A single MAC move during planned maintenance is not evidence of a broadcast storm.

### Step 4 — Inspect STP for the Exact VLAN/Instance

~~~text
show spanning-tree vlan 120
show spanning-tree vlan 120 detail
show spanning-tree interface Gi1/0/11 detail
show spanning-tree interface Gi1/0/12 detail
~~~

In the output, check:

1. **Root bridge ID and root port:** did they change from the intended topology? Do the inspected switches agree on the instance root?
2. **Port role/state:** are redundant links actually non-forwarding in that VLAN/instance? Are two parallel paths unexpectedly forwarding together?
3. **Topology change count / last change:** when did it increment and which port triggered it? Does it align with link flaps or MAC moves?
4. **Edge/PortFast, BPDU Guard/Filter, Root Guard, Loop Guard:** where are they enabled/disabled, and do they match port roles? Read live config rather than editing blindly.
5. **Trunk allowed VLANs, native VLAN, MST regions, LAG/MLAG:** is the link participating consistently in the instance?

Standard STP breaks redundant paths to protect topology. However, if BPDUs are filtered, a downstream device drops BPDUs, or STP domains mismatch, a loop can still form. **Disabling STP or BPDU Guard “to make traffic pass” is strongly discouraged.**

### Step 5 — Capture Packets at the Highest-Value Vantage Point

Prefer an authorized SPAN/mirror or capture tap. On a Linux host positioned to observe relevant traffic:

~~~bash
sudo tcpdump -i eth0 -e -nn -c 200 \
  'ether broadcast or ether dst 01:80:c2:00:00:00'
~~~

This example caps capture at 200 frames to prevent unbounded capture. It **does not capture all multicast or unknown unicast**, and may omit BPDUs due to switch mirroring/filtering. Useful Wireshark display filters include:

~~~text
eth.dst == ff:ff:ff:ff:ff:ff
stp
arp
bootp
~~~

Inspect source MACs, destination MACs, VLAN tags, frame types, repetition cadence, repeated identical ARP requests, and compare across capture points. Repeated ARPs **can** simply occur when a host gets no answer under normal conditions; do not label every repeated ARP a loop. Seeing identical frames cycling across multiple ports together with MAC moves and flood counters makes an L2 loop hypothesis much stronger.

**Protect evidence:** SPAN ports can drop packets under congestion; missing frames in one capture do not prove frames never existed. Limit capture duration and size, avoid saving sensitive payloads unnecessarily, and never intentionally create a loop in production to “confirm” it.

### Step 6 — Separate Loops from Competing Hypotheses

| Hypothesis | Expected evidence | Distinguishing test |
| --- | --- | --- |
| Loop from redundant L2 path | Same-VLAN flood spike, MAC flapping among cycle ports, duplicate circulating frames, STP failed to block | Cross-check cabling/trunks, STP role/state, MAC logs, dual-ended capture |
| Flapping physical uplink | Port up/down events, physical errors or loss of signal, TC rising with flaps, not necessarily a storm | Port logs, optical metrics, interface errors, TC timestamps; inspect cable/SFP per procedure |
| Single host flooding broadcasts | High ingress broadcast rate concentrated on one port, little or no MAC flapping | SPAN the source port; analyze frame types, host traffic, offending process |
| Unplanned STP root change | Root ID / root port shifts, BPDUs or logs record election event, path reconverges | Compare actual vs. expected root; check newly added switches/trunks and priorities |
| Out-of-sync LAG / MLAG | Member or port-channel abnormal state, MAC moves, uneven traffic distribution | Compare config on both ends, LACP state, allowed VLANs, MLAG consistency |
| Independent DNS / L3 / app fault | L2 counters, STP, and MACs stay stable while domain/API requests fail | Check DNS resolution, IP routes, TCP, TLS, and HTTP logs at exact timestamps |

Change only one controlled variable at a time; never simultaneously clear MAC tables, reset STP, alter VLANs, and shut down multiple ports such that you cannot tell which action changed behavior.

## 5. Three Worked Synthetic Scenarios

### Scenario A — Plugging In an Unmanaged Switch Creates a Loop

**Context:** Floor 3 VLAN 120 is stable. A small unmanaged switch gets plugged into two access ports in the same VLAN on SW-Access-3. Suppose the setup **does not receive/process valid BPDUs across that path** (BPDUs are filtered or not forwarded by the device), so neither link is blocked to break the forwarding cycle.

~~~text
SW-Access-3 Gi1/0/11 ----\
                          [Unmanaged switch]
SW-Access-3 Gi1/0/12 ----/
       (Two access ports in the same VLAN 120)
~~~

**Illustrative timeline:**

| Time | Observed data |
| --- | --- |
| 10:11 | VLAN 120 normal, ~400 broadcast pps on uplink |
| 10:12 | Staff plugs second cable into the small switch |
| 10:12–10:13 | Broadcast rate jumps >18,000 pps; CPU and output drops climb |
| 10:13 | Logs record MAC moves for multiple MACs between Gi1/0/11 and Gi1/0/12 |
| 10:14 | VLAN 120 hosts report DHCP, ARP, and gateway timeouts; other VLANs mostly unaffected |
| 10:15 | Cable trace confirms both cables enter the same small switch; neither port shows blocking for VLAN 120 |

**Classification:**

- **Symptom:** VLAN 120 hosts lose connectivity, DHCP/ARP time out, switch CPU and broadcasts spike.
- **Direct trigger:** an active forwarding cycle exists in VLAN 120, flooding/looping frames, churning the MAC table, and exhausting switch resources.
- **Verifiable root cause:** cabling practices allowed a redundant L2 path via an unmanaged switch, and STP/BPDU protection at that location did not operate as intended. Verify physical topology, port configs, and change history before concluding process gaps.

**Isolation and recovery:** under incident procedures, after confirming both cables form the cycle and assessing impact, coordinate with authorized staff to disconnect **one** redundant link or isolate the looping port while leaving one valid path intact. Record counters and logs before and after, confirm STP/port states, stable MAC tables, falling broadcast rates, and normal VLAN 120 gateway/DHCP/HTTP access. If physical inspection shows the unmanaged switch did not form a loop, revert to the single-source broadcast hypothesis.

### Scenario B — Many Topology Changes Without Any Loop

**Context:** A fiber uplink on SW-Access-5 suffers brief intermittent signal drops due to a faulty optic/cable. STP flips from primary to backup and back. Users experience multi-second dropouts, and logs show frequent topology changes.

| Illustrative evidence | Meaning |
| --- | --- |
| Uplink `Gi1/0/48` up/down logs align with TC increases | Link flapping is a strong hypothesis |
| Root bridge ID stays constant; root port occasionally switches | STP is reconverging to link state |
| Broadcast pps and MAC moves do not surge persistently | Lacks typical signs of a loop-driven storm |
| Optical Rx power fluctuates outside acceptable thresholds | Inspect fiber/SFP/connectors |

**Appropriate conclusion:** “STP changes correlate with uplink flaps, causing path-failover interruptions”; there is insufficient evidence of an L2 loop. Next, inspect optics/physical layer and replace components under change control, then monitor port flaps, TC counts, and live connectivity. Do not simply tune STP timers to mask a failing physical link.

### Scenario C — High Broadcasts from One Source, Not a Loop

**Context:** An IoT device with buggy firmware floods ARP requests at an abnormal rate. Ingress broadcast counters spike on `Gi1/0/24`; other ports mostly see egress flooding, the MAC table stays stable, and STP logs no topology changes.

Checks: briefly mirror `Gi1/0/24`, identify source MAC and ARP cadence; inspect endpoint CPU/counters; compare ingress rate with uplink and VLAN-wide egress growth. Once verified and approved, isolate the offending device or fix its firmware/config. The **direct trigger** may be host ARP flooding; the **root cause** is the device's defective packet logic or config once confirmed. Never blame STP simply because a broadcast storm happened in that VLAN.

## 6. Safe Response and Post-Remediation Verification

During an active storm, prioritize **isolating the exact VLAN/port** and protecting device management access. Accidentally shutting an uplink, root port, or port-channel can expand an outage. Before changing anything, preserve logs, config snapshots, counters, and current topology; review backup paths with the network owner.

| Phase | Actions | Completion criteria |
| --- | --- | --- |
| Initial collection | Record timestamps, impacted VLAN/ports, MAC moves, STP role/state, ingress/egress counters, CPU | Baseline and clear link between symptoms and location |
| Isolation | Use topology, per-port metrics, and logs to find source/cycle; rule out single-host broadcasts | At least one control check rules out competing hypotheses |
| Mitigation | Under approved procedure, isolate the exact redundant L2 path or offending sender | Valid paths remain intact; rollback plan exists |
| Recovery verification | Re-measure pps counters, drops, MAC stability, STP state/TC, and user checks | Symptoms clear across the entire affected scope |
| Recurrence prevention | Harden design and controls: edge/PortFast with BPDU Guard on endpoint ports; Root/Loop Guard, UDLD, storm control, change control, cable maps | Assigned owner, alert thresholds, and policy verification test |

**PortFast/edge** belongs on endpoint ports that cannot form transit paths; misconfiguring it on switch-to-switch links creates risk. **BPDU Guard** places an edge port into a protected error state upon receiving a BPDU, yet cannot catch every loop through a device that strips/drops BPDUs. **Loop Guard**, **Root Guard**, and **UDLD** address distinct failure modes and must fit the topology and platform capabilities. **Storm control** rate-limits flooded traffic per platform thresholds to contain blast radius, yet **does not remove an L2 cycle**; setting arbitrary thresholds can drop legitimate traffic.

Never create intentional loops on live user networks. For lab practice, use simulation or completely isolated switches/VLANs with supervision and a quick disconnect plan, never bridging back into production.

## 7. Concise Coordination Report Template

~~~text
Incident ID / timestamp and timezone:
Symptoms, start time, number of affected hosts:
Switch / VLAN / STP instance / involved ports:
Intended topology vs. actual topology:
Root Bridge ID, root port, port role/state:
Topology change count, last change time, and triggering port:
MAC move log (MAC, VLAN, two ports, timestamps):
Broadcast/multicast/unknown-unicast pps, interface drops, CPU:
Packet capture (vantage point, duration, filter, findings):
Hypotheses and control checks:
Verified direct trigger and supporting evidence:
Root cause or contributing conditions (if verified):
Mitigation action / rollback / assigned owner:
Before-after metrics and DHCP/ARP/gateway/application verification:
Prevention, alerting, follow-up owner, target date:
~~~

**Distinguish certainty levels:** “MAC moves and broadcast pps surged, suspecting a loop on two ports” is a **hypothesis**; “Two same-VLAN access ports connected via a mini-switch with neither port blocked, and after disconnecting the redundant link MAC moves and floods stopped” is a much stronger evidence chain. Verify design and configuration before labeling cabling governance as the root cause.

## 8. Practice Questions with Guided Answers

**Exercise 1 — Distinguishing TCNs from a Loop.** Over 30 minutes, VLAN 20's TC count rises 60 times, the root bridge ID stays unchanged, uplink `Gi1/0/49` goes up/down 60 times, broadcast pps stays near baseline, and no MAC flapping occurs. What conclusion fits best?

*Hint:* Data supports uplink flapping causing repeated STP reconvergence; there is no evidence of a loop or broadcast storm. Check optics/SFP/cables, interface errors, and timestamped logs. Do not disable STP just to reduce TC counts.

**Exercise 2 — Calculating Broadcast pps.** Ingress broadcast counter on `Gi1/0/12` climbs from 880,000 to 1,080,000 in 8 seconds without resetting. Compute the average rate.

*Answer:* (1,080,000 − 880,000) / 8 = **25,000 pps**. This metric is meaningful when compared against the port's own directional baseline and background load; do not convert directly to Mbps without knowing frame sizes.

**Exercise 3 — Does MAC Flapping Prove a Loop?** Logs show a VM's MAC moved once from Switch A to Switch B right during an HA failover. No TCs, storms, or duplicate frames occurred. Should you conclude a loop?

*Answer:* Not yet. A single MAC move matches failover or migration; verify HA logs, topology, and timestamps. Loops typically produce repeated moves across ports, abnormal flooding, and a closed forwarding cycle.

**Exercise 4 — Two Redundant Paths Both Forwarding.** Two switches are joined by two parallel links. On VLAN 120, both ports show forwarding and continuously learn each other's MACs while ARP flooding surges rapidly. What should you inspect before changing config?

*Hint:* Confirm whether the links are valid LAG members or two independent trunks; check STP instance and root, role/state, allowed VLANs, BPDUs, BPDU Filter, MLAG consistency, and MAC-move logs. Confirm actual topology, the impact of isolating one link, and rollback steps. Never shut down both links or disable STP blindly.

**Exercise 5 — Single-Host Broadcast Storm.** An access port receives 15,000 ARP broadcast pps from one MAC while STP is stable, the MAC table does not flap, and other ports see only egress flooding. Separate symptom, direct trigger, and root cause.

*Hint:* Symptom is slow DHCP/ARP/gateway and high broadcasts. Suggested direct trigger is excessive ARP generation by the host on that access port. Confirm the sender via port captures/counters, then inspect the device's firmware, config, or internal loop to determine root cause. Never blame STP without evidence.

## Takeaways

A **Layer 2 loop** is a cyclic forwarding topology; a **broadcast storm** is an overload of broadcast traffic; a **spanning-tree change** is a convergence or topology transition event that can be normal or abnormal. One can trigger another, yet they are distinct concepts. Reliable troubleshooting always captures **exact VLAN/instance and ports, timestamps, counter rates, MAC moves, root/port states, logs, and control checks**. Once isolated, mitigate in the exact spot and re-measure afterward rather than guessing at network configuration changes.
