# Evaluating Bonding or Teaming When a Member Link Fails

A server with two network ports aggregated into a single logical interface can still lose connectivity when one cable or switch port fails. Conversely, the failure may **not cause a total network outage**: only a subset of connections might time out, throughput might drop, or services might continue running with sharply higher latency. The outcome depends on the bonding/teaming mode, the state of each member, switch policy, and flow distribution.

This lesson belongs to the **Physical Layer** chapter of the `NETWORK_TROUBLESHOOTING` module. We use OS telemetry, switch metrics, NIC counters, packet captures, and logs to determine **which member failed, which layer detected the fault, how the aggregation group reacted, and the impact on applications**. The goal is gathering evidence before replacing cables, modifying LACP settings, or restarting networking.

Upon completion, you will be able to:

- Distinguish physical link failure, forwarding failure while link stays up, and degraded group capacity.
- Read Linux bonding, Linux team, and Windows NIC teaming/SET status on supported systems.
- Explain how active-backup, static aggregation, and IEEE 802.3ad/LACP behave when losing one member.
- Correlate local state with the LACP partner, port-channel, counters, logs, and TCP/HTTP-layer probes.
- Design controlled failover tests, measure packet loss and recovery time, and hand over evidence-based conclusions.

> **Convention:** `bond0`, `enp1s0`, `enp2s0`, `team0`, switch ports, and IP addresses in this lesson are examples. Run commands only on systems you are authorized to administer; actions that shut down ports or change configs must only be performed during approved maintenance tests.

## 1. What Does Bonding/Teaming Solve and What Does It Not Solve?

**Bonding** (typical Linux term) or **NIC teaming** (typical Windows term) combines multiple physical NICs into one logical interface to provide redundancy, traffic distribution, or both depending on the mode. The switch may treat those physical links as members of one logical group (*LAG*, *port-channel*) or as independent ports depending on design.

Diagram illustrating a dual-NIC server:

```text
                        SERVER                         SWITCH
                +--------------------+          +----------------------+
Application --->| bond0  10.20.0.15  |          |       LAG 20         | ---> network
                |   /            \   |          |     /        \       |
                | enp1s0      enp2s0 |--cable 1-| Eth1/1    Eth1/2     |
                |                    |--cable 2-|         (same group) |
                +--------------------+          +----------------------+
```

In **active-backup**, only one member actively forwards data at a time; the other remains on standby. The switch normally does not need LACP configured for this mode. In **802.3ad/LACP**, multiple members can transmit simultaneously, provided both ends agree on the same aggregator and ports meet eligibility criteria.

A two-link group **does not automatically** protect against every failure:

- Two cables traversing the same patch panel or terminating on the same switch still share single points of failure.
- VLAN, ACL, routing, DNS, TLS, or application faults behind the LAG do not disappear because two NICs exist.
- A port reporting `UP` yet dropping one direction of packets or misconfigured may go undetected by carrier-only monitoring.
- One failed member can cause partial impact depending on flow hashing, traffic direction, and switch port selection.
- Policies such as `min_links` can deliberately bring the logical carrier down when active members fall below the threshold.

**Always verify how the host and switch actually aggregate NICs before predicting behavior when one member fails.**

## 2. Four Status Layers to Observe

| Observation Layer | Question | Practical Evidence |
|---|---|---|
| **Physical link (L1)** | Does the NIC have carrier? Did speed/duplex negotiate? Are there optical/cable/CRC errors? | `ethtool`, `ip link`, NIC and switch counters, transceiver/LOS alerts if supported |
| **Member and group (L2)** | Is the member selected or excluded from the bond/LAG? Are actor and partner synchronized, collecting, and distributing? | `/proc/net/bonding/bond0`, LACP status on both ends, team/port-channel logs |
| **IP/TCP connectivity (L3/L4)** | Which path do real flows take? Are there SYN retransmissions, connection resets, or route changes? | `ip route get`, TCP probe to target/port, `ss`, packet capture at appropriate point |
| **Service (L7)** | After the event, do DNS/TLS/HTTP and business transactions respond within expected latency? | `curl`, request IDs, 5xx/timeout rates, application and gateway monitoring |

The difficulty lies in separating two scenarios:

1. **Explicit link-down:** unplugged cable, transceiver signal loss, switch port down. The kernel sees `NO-CARRIER`; bonding fails over or drops the member depending on mode.
2. **Link-up without proper forwarding:** unidirectional drops, switch port on wrong VLAN/port-channel, hashing issue, ACL, switch upstream fault, or unsynchronized LACP partner. The NIC may still report `LOWER_UP`; inspect LACP, counters, and real traffic.

A single successful `ping` does not prove both members are healthy: test packets may consistently hash onto the surviving member while other flows hash onto the failing path.

## 3. How Bonding Modes Affect Behavior When One Member Fails

On Linux, `/proc/net/bonding/<bond-name>` usually shows `Bonding Mode`; common names and key behaviors:

| Linux Mode | Common Forwarding Behavior | When One Member Is Detected Failed | Switch Considerations |
|---|---|---|---|
| `mode=1` — **active-backup** | One active slave, others standby | Fails over to remaining eligible member; brief packet loss possible during detection/switchover | Normally no LAG/LACP required; depends on MAC/VLAN design |
| `mode=4` — **802.3ad (LACP)** | Eligible members share an aggregator; distributed via hash/selection | Failed member leaves group; flows remap to surviving members if aggregator remains eligible | Both ends must run compatible LACP; check actor/partner, speed, and key |
| `mode=2` — **balance-xor** | Selects port via hash | Can shift flows to other members once failure is detected | Usually requires matching static LAG on switch; **do not** run LACP if static is intended |
| `mode=0` — **balance-rr** | Distributes consecutive packets across members | Remaining active members keep transmitting; packet reordering can occur | Requires compatible switching design; do not assume LACP equivalence |
| `mode=3` — **broadcast** | Sends copies of every frame out all members | Path remains via other members | Requires understanding duplicate handling and specialized design |
| `mode=5` — **balance-tlb** | Balances outbound load, receives primarily via one member | Driver can redistribute outbound traffic and change receiving member | No standard switch LAG required; subject to driver/feature constraints |
| `mode=6` — **balance-alb** | TLB plus IPv4 receive balancing using ARP-related mechanisms | Can reassign members used for transmit/receive | Watch ARP, neighbor caches, and protocol constraints |

Two implementations may both be called "teaming" while differing drastically in mode, distribution algorithm, and recovery. Linux options such as `miimon`, `arp_interval`, `updelay`, `downdelay`, `primary_reselect`, or `min_links` alter monitoring or state decisions; record **active runtime values**, never infer them from mode alone.

### 3.1. Active-Backup: Prioritizing Failover

Suppose `enp1s0` is active and `enp2s0` is standby. If `enp1s0` loses carrier and the monitor detects it, the bond can promote `enp2s0` to active. Outage duration depends on polling interval, port selection delay, switch neighbor/MAC updates, routing/ARP, and application tolerances.

**Do not assume** the primary port always takes back over upon recovery: `primary` and `primary_reselect` policies may keep the current active port to avoid flapping.

### 3.2. 802.3ad/LACP: Prioritizing Healthy Aggregation

LACP exchanges port-aggregation capabilities between both sides. A member **with carrier** that is not selected/synchronized or not in proper forwarding state may still **carry zero user traffic**. Common labels include actor/partner, aggregator ID, partner key, `collecting`, and `distributing`; interpret per specific device/kernel.

With two bundled 10 Gb/s ports:

- When both are active, aggregate traffic across **multiple flows** can utilize both ports if the hash algorithm distributes evenly.
- **A single TCP flow** under standard LAG hashing still maps to one member; do not expect one flow to hit 20 Gb/s.
- When one member leaves the group while one eligible member remains, total capacity drops from two paths to one. High traffic can cause queuing, drops, and higher latency.
- If `min_links=2`, losing one member can cause the bond to mark logical link down **as designed**, even though one physical port remains up.

Forwarding capacity also depends on switch/LAG and redundancy design. Never cite "2 × NIC speed" as expected application throughput without multi-flow, bidirectional measurements accounting for overhead.

### 3.3. Static LAG or Non-LACP Teaming

Some deployments use static port groups or independent algorithms not requiring LACP negotiation on the switch. If the switch runs LACP while the host runs an incompatible mode, members may become suspended/individual or traffic may misdistribute. **Never enable LACP on one side merely because two cables plug into the switch**; confirm the end-to-end design.

## 4. Diagnostic Workflow: From Symptom to Faulty Member

This workflow prioritizes repeatable read-only checks.

### Step 1 — Describe the Incident, Scope, and Baseline

Record specifically:

- Start time, most recent changes (cable, SFP, switch firmware, driver, NIC, bonding mode, MLAG).
- Impact: total outage, 30% request timeouts, reduced throughput, one subnet/VLAN affected, or all traffic.
- Affected clients/applications; source and destination IPs, protocol/port, IPv4/IPv6, retry counts.
- Healthy baseline: were both members up? Which port was active? How many members were distributing in the LAG?

Example: "Since 09:05 ICT, 18/60 HTTPS requests from a client group to an internal service timed out; `bond0` remains `UP` yet RX errors are rising on `enp2s0`. Both members were previously forwarding under LACP." This captures symptoms and an initial lead, **without yet** proving port 2 is the root cause.

### Step 2 — Verify Link Architecture and Ownership Boundaries

Map server NIC ↔ cable/SFP ↔ switch port ↔ port-channel ↔ upstream network. Check:

- Do both ports connect to the same switch, a stack/MLAG pair, or two independent switches?
- Does the host use active-backup, LACP, static LAG, teamd, Windows LBFO, or Switch Embedded Teaming (SET)?
- Do both members share identical VLAN/MTU, speed/duplex, and expected uplink/paths?
- Does traffic traverse an intermediate device (firewall, proxy, gateway) that can produce physical-like symptoms?

One member on switch A and another on switch B can **only** join the same LAG if the switch architecture supports appropriate multi-chassis aggregation. Forcing two independent switches into one LACP group causes misbehavior.

### Step 3 — Read Logical Bond and Individual Member Status

Record both **bond master** and **slaves** with aligned timestamps; compare against baseline and switch. In active-backup, inspect the active slave. In LACP, inspect aggregator, actor/partner, and member states. Never stop at "bond0 UP."

### Step 4 — Cross-Check Switch Side and Physical Counters

Inspect:

- Admin state / operational link state, speed, duplex, transceiver status, and optical power if applicable.
- Port membership in LAG, LACP actor/partner, collecting/distributing, and member flap logs.
- CRC/FCS, symbol/alignment, input/output errors, drops, pause frames, and link-flap counters.
- Trunk/access VLANs, MTU, port-channel/MLAG state, and security policies if link stays up yet traffic drops.

**Compare counter deltas** across an active traffic window rather than concluding from historical totals left over from last month.

### Step 5 — Probe Real Traffic, Isolating Single or Grouped Flows

Send tests matching affected sources/destinations: DNS if needed, TCP connect to target port, TLS/HTTP, or business calls. With LACP, a single flow may traverse only one member, so observe **multiple valid flows** and per-link results (counters/captures). Never flood production just to "force" hash distribution.

### Step 6 — Correlate Events and Conclude

A strong conclusion chains: **member X had physical or LACP fault → bond/switch observed state Y → flows Z were affected over window T → after remediation, state and error rates returned to baseline**. If any link in the chain is missing, record open questions explicitly.

## 5. Linux: Inspecting Bonding and Member Status

### 5.1. Viewing Bond Master, Members, and IP Path

On Linux with kernel bonding:

```bash
# Kernel-exposed bond details (if bond0 exists)
cat /proc/net/bonding/bond0

# Detailed state of bond and member interfaces
ip -d link show bond0
ip -d link show enp1s0
ip -d link show enp2s0

# Master/slave relationship, addresses, and counters
ip -br link
ip -s link show dev bond0
ip -s link show dev enp1s0
ip -s link show dev enp2s0

# Check how the kernel routes toward the destination
ip route get 198.51.100.25
```

**Hypothetical** abbreviated `/proc/net/bonding/bond0` output in active-backup:

```text
Ethernet Channel Bonding Driver: vX.Y.Z
Bonding Mode: fault-tolerance (active-backup)
Primary Slave: enp1s0
Currently Active Slave: enp2s0
MII Status: up
MII Polling Interval (ms): 100
Up Delay (ms): 0
Down Delay (ms): 200

Slave Interface: enp1s0
MII Status: down
Speed: Unknown
Duplex: Unknown
Link Failure Count: 3

Slave Interface: enp2s0
MII Status: up
Speed: 10000 Mbps
Duplex: full
Link Failure Count: 0
```

**Interpretation:** At capture time, the bond reports carrier up using `enp2s0`; `enp1s0` is detected down. `Link Failure Count: 3` is a historical counter and **does not** mean three drops happened during this single outage; check before/after snapshots and event timestamps.

Some systems manage bonding via NetworkManager, systemd-networkd, or other tools. `/proc/net/bonding/bond0` reflects active kernel state; managed config files may differ if unapplied. Never edit files, sysfs, or NetworkManager profiles merely to inspect.

### 5.2. Reading 802.3ad/LACP from Linux

**Hypothetical** abbreviated output in mode 4:

```text
Bonding Mode: IEEE 802.3ad Dynamic link aggregation
MII Status: up
MII Polling Interval (ms): 100
802.3ad info
LACP rate: fast
Min links: 1
Aggregator selection policy (ad_select): stable
Active Aggregator Info:
    Aggregator ID: 1
    Number of ports: 1
    Actor Key: 17
    Partner Key: 17
    Partner Mac Address: aa:bb:cc:dd:ee:ff

Slave Interface: enp1s0
MII Status: up
Aggregator ID: 1

Slave Interface: enp2s0
MII Status: down
Aggregator ID: 2
```

Real outputs may also include `Actor Churn State`, `Partner Churn State`, `Actor/Partner State`, and differing addresses depending on kernel/driver. Never read only `MII Status: up` on the bond and assume both members are forwarding. Check **active aggregator, port count, every member, switch partner, and collecting/distributing state**.

Having `Number of ports: 1` after a member failure can be completely expected when `Min links: 1`, though capacity is degraded. With `Min links: 2`, logical carrier may go down when only one member survives. Document this policy when explaining a full outage triggered by a single member failure.

### 5.3. Verifying NIC/Carrier and Driver Counters

```bash
# Inspect link negotiation: speed, duplex, auto-negotiation, link detected
sudo ethtool enp1s0
sudo ethtool enp2s0

# Driver/NIC-provided counters (names depend on NIC)
sudo ethtool -S enp1s0
sudo ethtool -S enp2s0

# Kernel interface statistics
ip -s link show dev enp1s0
ip -s link show dev enp2s0
```

Fields to watch depending on driver: `rx_crc_errors`, `rx_errors`, `tx_errors`, `rx_dropped`, `tx_timeout`, `carrier_changes`, `link_down_events`, PHY/FEC errors, and optical telemetry if supported. Counter names and semantics are not fully standardized across NICs; some counters reflect queue drops, filtering, or resource pressure rather than cable damage.

Suppose `rx_crc_errors` on `enp2s0` grows from 200 to 960 over 60 seconds of traffic while `enp1s0` stays flat. That is **link-layer evidence of frame corruption on `enp2s0`'s receive path**, prioritizing inspection of cabling, optical module, connectors, switch port, speed/FEC, and EMI, without yet naming which end caused the errors. Cross-check switch counters and optical DOM if available.

### 5.4. Link and Bonding Event Logs

```bash
# Kernel logs; filter relevant events rather than dumping everything
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager

# On applicable hosts, inspect NetworkManager logs if needed
journalctl -u NetworkManager --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Time windows and service names are illustrative. On Linux distributions without NetworkManager or journald, equivalent log sources vary. Align host and switch clocks before ordering events; carrier loss, LACP timeouts, and application timeouts may be separated by a few seconds.

### 5.5. Reading Active Configuration Without Modifying It

On some Linux systems, bonding parameters can be read at:

```bash
cat /sys/class/net/bond0/bonding/mode
cat /sys/class/net/bond0/bonding/slaves
cat /sys/class/net/bond0/bonding/miimon
cat /sys/class/net/bond0/bonding/arp_interval
cat /sys/class/net/bond0/bonding/min_links
cat /sys/class/net/bond0/bonding/active_slave
```

Paths and parameters may differ or be absent depending on mode, kernel version, and bonding module. `miimon` usually sets the carrier polling interval (ms); `arp_interval` supports ARP-based monitoring in compatible configs/modes. ARP monitoring and MII monitoring have different mechanisms and limits; **never enable both arbitrarily or modify them** without verifying mode and driver requirements. `miimon` observes only carrier signals, so it can miss cases where carrier stays up while external forwarding fails.

### 5.6. Linux `teamd` Differs from Linux Bonding

Some systems use Linux `team` with the `teamd` daemon and lack `/proc/net/bonding/team0`:

```bash
# If teamdctl exists and team0 is managed
teamdctl team0 state dump
ip -d link show team0
ip -s link show dev team0
```

Team state reveals runner (*activebackup*, *lacp*), ports, link watchers, and related states. Do not assume `Bonding Mode`/`MII Status` fields from kernel bonding apply to `teamd`. On systems using NetworkManager or newer drivers, verify the actual teaming mechanism and its data source.

## 6. Windows: LBFO, SET, and Inspection Tools

On Windows, teaming depends on **OS edition and team type**. LBFO (Load Balancing/Failover) uses `Get-NetLbfo...` cmdlets on supported Windows Server versions; **Switch Embedded Teaming (SET)** integrates with the Hyper-V virtual switch and is not managed as an LBFO team. Some Windows client editions or configurations lack these cmdlets.

### 6.1. Viewing Physical NICs, Speed, and Counters

In PowerShell with appropriate privileges:

```powershell
# Adapter states
Get-NetAdapter |
  Select-Object Name,InterfaceDescription,Status,LinkSpeed,MacAddress

# RX/TX/error statistics provided by adapter and driver
Get-NetAdapterStatistics -Name "Ethernet 1"
Get-NetAdapterStatistics -Name "Ethernet 2"

# Cross-check host IP routes if needed
Get-NetRoute -AddressFamily IPv4
```

Example: `Ethernet 1` is `Disconnected` while `Ethernet 2` remains `Up`; this reflects physical/driver state on the host, **without yet** confirming the team failed over properly or applications still work. Windows/NIC counters differ in naming from Linux; take two time-separated snapshots and compute deltas.

### 6.2. If the System Uses LBFO

```powershell
# Run only on systems with LBFO cmdlets
Get-NetLbfoTeam
Get-NetLbfoTeamMember

# View details of a named team
Get-NetLbfoTeam -Name "ProdTeam" | Format-List *
Get-NetLbfoTeamMember -Team "ProdTeam" | Format-List *
```

Fields to verify depending on OS version: teaming mode (switch-independent, LACP, static), load-balancing algorithm, member status, active/standby status, and overall team state. Calling it "teaming" does not mean the switch uses LACP: switch-independent mode normally uses no port-channel, whereas LACP mode requires matching switch configuration.

If cmdlets are missing, do not immediately conclude "no teaming exists": it may be SET, vendor driver teaming, a different Windows edition, or an uninstalled module.

### 6.3. If the System Uses Hyper-V SET

```powershell
# List virtual switches and teaming config when Hyper-V cmdlets are available
Get-VMSwitch
Get-VMSwitchTeam
```

SET manages member NICs through the Hyper-V virtual switch and has its own modes and constraints. In typical SET deployments, traffic distributes using switch-independent mechanisms; do not directly apply LBFO LACP/static assumptions. Match virtual switch names to physical adapters, inspect host/vNIC states, and test from the affected VM/host. Exact syntax and fields depend on Hyper-V version; check `Get-Command Get-VMSwitchTeam` or built-in help.

### 6.4. Vendor-Managed Hardware Teaming

Some environments use NIC vendor utilities, firmware, or proprietary drivers. Despite different UIs, reports must still cover consistent fields: mode, member mapping, carrier/duplex, member state, event timestamps, switch ports, and traffic test results. Avoid editing teams with a different tool than the official manager without understanding interactions.

## 7. Switch: Why Both Sides Must Be Cross-Checked

Linux bonding may report a member `up` while the switch drops the port from the LAG due to a partner mismatch. Conversely, the switch may report a port `connected` while the host NIC experienced brief carrier loss. Record the **server port ↔ switch port mapping** using LLDP, verified cable diagrams, or patching records.

Evidence collection table:

| Switch Item | What to Record | Significance |
|---|---|---|
| Port state | admin up/down; oper up/down; flap timestamps | Separates intentional shutdown from carrier loss |
| Physical | speed/duplex, FEC, optical DOM if present, cable diagnostics | Verifies compatibility and physical signal |
| Interface counters | CRC/FCS, input/output errors, drops, discards, pause, link-flaps | Shows deltas and error direction alongside host NIC |
| LAG/port-channel | Group ID, member selected/suspended/individual, active forwarding count | Reveals forwarding faults even when physical link is up |
| LACP | system ID, port key, actor/partner state, sync, collecting, distributing, timeout | Verifies both sides agree on config and aggregator |
| VLAN/MTU | trunk allowed VLANs, access VLAN, native VLAN, MTU, policies | Finds mismatched members dropping traffic per flow/VLAN |
| Topology | standalone switch, stack, MLAG peer/uplinks and events | Identifies shared faults or state drift between chassis |

Switch command syntax depends on vendor and firmware. Cisco devices may support `show etherchannel summary`, `show lacp neighbor`, `show interfaces counters errors`; Juniper commonly uses `show lacp interfaces` and `show interfaces extensive`. **Use verified read commands for the running platform**, never assuming identical syntax across models.

### 7.1. Both Ends Disagree on LACP

If the host reports mismatched actor/partner keys or the switch reports a member `individual` or `suspended`, compare:

- Are both ends configured for LACP, or is one side static?
- Are ports assigned to the right aggregator/port-channel? Do members share matching VLANs, MTU, and speed?
- Do system ID/partner IDs point to the right switch or MLAG cluster?
- Is a member `collecting` without `distributing`, or churning periodically?
- Do LACP logs show repeated timeouts or ports moving aggregators?

A physical port being up **does not mean it is eligible to forward flows** across a LAG. If only one flow fails, capture switch hash rules and the failing flow's IP/ports; never change the entire LAG hash algorithm just to test.

### 7.2. Unidirectional or Per-VLAN Failures

When only certain VLANs or source IPs fail, look for config inconsistencies across members: differing allowed VLANs, mismatched MTU, per-interface ACLs, or unidirectional forwarding bugs. LACP will not necessarily catch these if LACPDU frames still pass.

If host packet captures show outbound traffic with no replies, **you do not yet know where packets dropped**: check switch ingress/egress counters/captures and the return path. With LAG hashing, the switch may choose different members for send vs. receive directions.

## 8. Observing Traffic and Impact on TCP/HTTP

### 8.1. Using Probes Matched to What Needs Proving

From the exact affected host:

```bash
# Verify route toward target
ip route get 198.51.100.25

# TCP connect to service port (does not validate TLS/HTTP)
nc -vz -w 3 198.51.100.25 443

# Bounded HTTP/TLS probe with cumulative timestamps
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} http=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health

# Current TCP sockets toward target port
ss -nto '( dport = :443 )'
```

`time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative timestamps from request start**, not isolated phase durations. `http=000` means no valid HTTP status was received; check `curl`'s stderr. DNS can resolve different IPs across runs, so record the exact IP connected to.

An `ESTAB` TCP socket does not prove TLS/HTTP is healthy; an HTTP 200 on `/health` does not represent all application transactions. Track error rates, latency, and request IDs over a window long enough to capture intermittent faults.

### 8.2. Where to Place Packet Captures

When packet capture is authorized, collect small targeted samples:

```bash
# On logical bond: inspect TCP/ICMP from host perspective
sudo tcpdump -ni bond0 -tttt -c 50 'host 198.51.100.25'

# On each physical slave: inspect which flows traverse which member
sudo tcpdump -ni enp1s0 -tttt -c 50 'host 198.51.100.25'
sudo tcpdump -ni enp2s0 -tttt -c 50 'host 198.51.100.25'
```

Run captures **during the exact window containing relevant traffic** and verify filters match real IPs, NAT, VLAN tags, and bonding mode. On the logical bond, packets may be visible before/after distribution, so capturing on the bond cannot prove which cable carried the packet. NIC offloads (GRO/LRO/TSO) can make packet sizes or views differ from the wire; never infer MTU faults from a single capture alone.

With LACP, outbound and inbound flows can be hashed independently by **the two ends**. Seeing a flow only on `enp1s0` does not mean `enp2s0` is dead; evaluate the whole group using multiple valid flows, per-member byte/packet counter deltas, and switch state. Opening multiple TCP connections may still hit the same hash bucket if the hashed header fields do not vary.

### 8.3. Degraded Throughput Does Not Equal Link Down

Suppose two 10 Gb/s members normally distribute multiple flows smoothly. When reduced to one 10 Gb/s member, total traffic spikes can fill interface queues and drop packets. Application symptoms may appear as rising p95 HTTP latency, TCP retransmissions, or 502/504 errors from gateways. That is an **indirect effect of capacity reduction**; HTTP status codes cannot tell which link failed.

If using `iperf3` in an approved test environment:

```bash
# Short single-stream example; only when test endpoint is authorized
iperf3 -c 198.51.100.25 -t 5 -P 1
```

A single stream `-P 1` does not measure total LAG capacity. Testing multi-flow distribution requires careful design on both sides and load limits; never generate dozens of streams in production unapproved. Single-flow speed is also shaped by CPU, congestion control, receiver buffers, disk, and upstream paths, so inspect per-member counters alongside throughput.

## 9. Hypothesis Matrix When a Member Link Fails

| Symptom | Priority Hypothesis | Distinguishing Test | Insufficiently Supported Claim |
|---|---|---|---|
| Member A `NO-CARRIER`, active-backup switches to B; client still works | A lost physical link, B took over active role | Compare host/switch logs, `Currently Active Slave`, test TCP/HTTPS post-switch | Whether A failed due to cable or SFP without optics/counters |
| Bond `UP`, LACP active aggregator drops from 2 ports to 1 | One member excluded from LAG; group degraded | Check member & partner state both sides, `min_links`, traffic deltas | That all flows will drop throughput equally |
| Both members carrier up; switch marks one `suspended` | LACP/static mismatch or port ineligible | Check system ID/key, mode, speed, VLAN, switch logs | Exact misconfigured field without comparison |
| Some flows time out, others work; errors tied to one switch member | Hash maps flows onto a blackholed path | Map flow hashes, simultaneous host/switch counters/captures | That DNS/TLS is definitely the cause |
| RX CRC climbs rapidly on member B | Link-layer error on B's receive path | NIC/switch deltas, cable/optics/FEC, port change logs | That B's cable is definitely bad without checking both ends |
| One member down, bond logical down with `min_links=2` | Logical carrier dropped per minimum-link policy | Read config and active aggregator port count | That the bonding driver itself crashed |
| Carrier up, LACP synced, only VLAN 120 fails | Inconsistent VLAN/MTU/policy forwarding or upstream fault | Compare VLAN/MTU/ACL across members, tagged traffic per flow | That healthy LACP proves all VLANs forward properly |
| 1–2 second outage when active-backup swaps members | Detection/switchover/MAC learning convergence time | Time-correlate link events, ARP/CAM logs, client retransmissions | That outage lasted long enough to blame the app |

How to use the matrix: never jump from one row straight to "replace cable." Each hypothesis needs **testable predictions** and a control; e.g., member A logs down on both host and switch while B stays carrier up, LACP forwards, and post-failover traffic succeeds.

## 10. Case Study A: Active-Backup Switches Ports Yet Brief Outage Occurs

### 10.1. Hypothetical Context

A Linux server runs `bond0` in `active-backup`:

- `enp1s0`: primary, connected to switch A.
- `enp2s0`: backup, connected to switch B.
- Bond IP is `10.20.0.15/24`, routing via `10.20.0.1`.
- At 09:12, clients observe ~3 seconds of HTTP timeouts, then service recovers.

Initial evidence:

```text
09:12:01 kernel: enp1s0 Link is Down
09:12:01 bonding: bond0: link status definitely down for enp1s0
09:12:02 bonding: bond0: making interface enp2s0 the new active one
09:12:03 gateway: first successful request to 10.20.0.15
```

Logs are illustrative; real output varies by driver/Linux distribution and timestamp format.

### 10.2. Systematic Verification

1. Read `/proc/net/bonding/bond0`: confirm `Bonding Mode: active-backup`, `Currently Active Slave: enp2s0`, `MII Status: up`, and each member's state.
2. Compare host link-flap logs with switch A: did the port serving `enp1s0` genuinely lose carrier? Did CRC/optical errors rise beforehand?
3. Verify B actually passes traffic on the target VLAN, not just carrier up. Check MAC learning/neighbor tables on gateway/switch during active switchover.
4. Use request IDs or timestamped TCP/HTTPS probes from clients before, during, and after the event to measure outage duration.
5. Keep the recovered state intact; if the issue does not recur and no maintenance test is scheduled, do not intentionally pull cables just to prove failover.

**Sound conclusion if traces align:** A lost carrier, the driver switched the bond to B, and traffic recovered after detection/convergence. However, if 3 seconds exceeds baseline expectations, analyze link-detection intervals, MAC/ARP learning, STP/port policies, and application retry delays. Do not conclude either the cable or switch A is faulty without two-end physical checks.

### 10.3. Extension: What if B Is Up Yet Unusable?

If `enp2s0` has carrier yet switch B's port has the wrong VLAN or an ACL block, the bond may transition active state successfully while traffic **drops completely**. That is a **link-up blackhole**; inspect VLANs, gateway reachability, captures on B, and switch ingress/egress. MII monitoring cannot catch this because carrier stays up.

## 11. Case Study B: LACP Loses One Member, Partial Requests Time Out

### 11.1. Hypothetical Context

Two 10 Gb/s ports `enp1s0` and `enp2s0` form `bond0` mode 4 with `min_links=1`, paired with port-channel 20 on the switch. After swapping an optical module on one end, some client requests time out while others succeed.

Hypothetical evidence at 09:20–09:25 ICT:

| Measurement Point | Data | Interpretation |
|---|---|---|
| Host NICs | Both `enp1s0` and `enp2s0` report carrier up | Confirms only electrical/optical link to the near device |
| Bond | Active aggregator has 1 port; `enp2s0` is outside the active aggregator | Group lacks one eligible member |
| Switch | Port Eth1/2 `suspended` due to LACP partner/key mismatch | Evidence of invalid LACP state on this port |
| Counters | Eth1/1 increments bytes/packets; Eth1/2 shows zero user traffic growth despite link up | Consistent with one member not forwarding |
| Client | Some service flows fail right after optics swap, others succeed | Must determine whether failure stems from reduced capacity, hash/routing, or another component |

**Important note:** When one member is properly excluded from an aggregator while the surviving member is healthy, LACP shifts flows onto the surviving member; **never automatically assume** 30% of flows kept hashing onto the suspended member. Measure whether client timeouts stemmed from overload on the surviving member, forwarding faults outside the LAG, transient convergence drops, or an independent cause.

### 11.2. Distinguishing Tests

- Compare LACP actor/partner and system/key settings on **both sides**; verify Eth1/2's optics/port physically connects to the right host NIC.
- Compare port-channel membership and counters before/after the event; inspect config change logs, VLANs, MTU, speed/FEC.
- Test failing flows from the same source, recording target IP/port and HTTP request IDs while watching per-member counter deltas on host and switch.
- Inspect queues, drops, and throughput on the surviving member to separate *capacity shortage* from *misforwarding*.
- If config mismatch is found, document the exact fix, expected impact, and re-measure both ports after change approval.

**Valid conclusion:** LACP excluded Eth1/2 from forwarding due to partner/key mismatch, reducing the bundle to one member. Whether application timeouts directly resulted requires evidence covering overload, routing, packet drops, or convergence timing. Do not conflate "degraded bundle" with "root cause of every HTTP timeout proven."

## 12. Designing a Controlled Failover Test

A proper failover test validates **service behavior when losing one member**, not merely watching a "bond up" status line.

### 12.1. Prerequisites and Baseline

Before testing, align with service and network owners on:

- Bonding/teaming mode, identities of both members, switch ports, and LAG group.
- Authorized window, impact boundaries, and rollback steps if recovery fails.
- Baseline metrics: link/LACP status, counters, throughput, latency, TCP errors, HTTP success rate.
- Measurement tools with explicit timeouts, timestamps, and request IDs from realistic client vantage points.
- Acceptance criteria: e.g., "outage <= N seconds", "post-convergence error rate below SLO", "logical link stays up with min_links=1"—derived from actual system requirements, not arbitrary defaults.

Only in an approved environment/window should operators simulate losing a member via an appropriate mechanism (such as controlled switch port shutdown or planned cable disconnect). **Never run commands to disable NICs on production hosts merely to satisfy a test exercise.**

### 12.2. Quantities to Record

| Metric | Where to Measure | What to Watch |
|---|---|---|
| T0 — member fault injected | Port event logs, OS link logs | Exact time link/port went down |
| T1 — bond/team detects fault | Bond status, event logs, LACP | Detection delay and active/aggregator switchover |
| T2 — surviving path ready | Switch LAG, member counters, gateway reachability | Traffic actively flowing via backup/surviving member |
| T3 — service recovers | TCP/HTTPS logs and app monitoring | Requests succeeding steadily; latency/errors back to baseline |
| Post physical recovery | Bond/LACP state, counters, traffic distribution | Member rejoins group or stays standby per policy |

Failover durations calculated across different devices are meaningful only when clocks are synchronized or offsets recorded. HTTP probes with 5-second timeouts cannot by themselves prove failover took exactly 5 seconds: results depend on request timing, retries, session reuse, and application behavior.

### 12.3. Multi-Dimensional Verification

- **Active-backup:** Does losing active switch to standby? Does losing standby impact services? Upon recovery, does port selection follow policy?
- **802.3ad:** Does the distributing member count drop? Does logical carrier obey `min_links`? Do throughput and latency meet service targets on one member?
- **Both:** Verify IPv4/IPv6, critical VLANs, inbound and outbound directions, multiple valid flows, and real app calls. Never rely solely on `ping`.
- **Recovery:** Watch out for a recovering member repeatedly flapping, causing repeated active re-elections or LAG churn.

If the test causes errors exceeding approved thresholds, abort per procedure and restore state. Never alter multiple parameters simultaneously, or you lose the ability to link effects to causes.

## 13. Common Pitfalls

| Hasty Claim | Why Wrong | Appropriate Action |
|---|---|---|
| "Bond0 UP means both cables are healthy" | Master can be up with only one member or a carrier-only member | Inspect each slave, aggregator/LACP, switch ports, and counters |
| "Two 10G NICs mean one TCP flow gets 20G" | LAG hashing normally pins one flow to one member | Test multiple flows and bounded aggregate capacity |
| "Link up means forwarding is correct" | VLAN, ACL, MTU, LACP state, or unidirectional paths may be wrong | Compare port-channel, counters, and traffic on both ends |
| "Losing one member must always be zero-disruption" | Detection and convergence take time; brief drops/retries can happen | Measure T0–T3, TCP/HTTP impact, and SLO compliance |
| "One member down bringing the bond down means a driver bug" | `min_links` or health policies may intentionally drop logical carrier | Check mode, `min_links`, and aggregator state |
| "Ping works, so the entire LAG is healthy" | Ping usually exercises one path/hash and does not represent apps | Test real TCP/TLS/HTTP and multiple flows if needed |
| "Rising RX dropped proves a bad cable" | Drops may come from queues, filtering, or resource pressure | Check driver counter definitions, CRC/FCS/PHY, and switch |
| "SSL errors after failover mean bonding broke TLS" | Could be connecting to a different backend node with different cert/SNI | Record actual IP, TLS termination point, certificate, logs |
| "LACP suspended means 50% of flows definitely fail" | Switch/host normally exclude ineligible members from hashing | Check actual distribution and saturation on surviving member |
| "Changing miimon, hash, LACP, and VLAN together to fix it" | Cannot tell which change worked and increases outage risk | State hypothesis and distinguishing test before each change |

## 14. Practice Exercises

### Exercise 1 — Active-Backup and Logical Carrier

A Linux host has `bond0` mode 1; primary `enp1s0` loses carrier while `enp2s0` stays up. `/proc/net/bonding/bond0` shows `Currently Active Slave: enp2s0` and `MII Status: up`.

**Question:** What can you conclude, and what must you verify to confirm applications are unaffected?

**Suggested answer:** There is evidence the bond switched to the standby port and the master retains carrier. It does not prove VLAN/routing/TCP/TLS/HTTP work or that zero packets dropped during switchover. Test from real clients, inspect request IDs, latency, errors, MAC/ARP/gateway tables, and B's switch logs/counters during the switchover window.

### Exercise 2 — LACP and `min_links`

Two LACP members with `min_links=2`. One cable breaks, leaving switch and host with one eligible member; the bond master reports link down.

**Question:** Is this necessarily a bonding software bug?

**Suggested answer:** No. Under mode 802.3ad with a minimum threshold of 2, dropping logical carrier is the policy-compliant response when only one member remains. Verify actual config, availability/capacity goals, and design intent; never lower `min_links` before understanding why the threshold was set.

### Exercise 3 — Carrier Up Yet Invalid LACP

Both NICs report `Link detected: yes`. Linux bonding shows only one port in the active aggregator, while the switch marks the other `individual`/`suspended`.

**Question:** Why is "healthy physical link" insufficient? What test comes next?

**Suggested answer:** Carrier confirms only the near-end physical signal, not LACP synchronization and forwarding. Compare system ID/key, partner state, mode on both ends, cable mapping, switch logs, speed/duplex, VLANs, and per-member counters. Identify the synchronization mismatch before changing configuration.

### Exercise 4 — CRC Rising on One Side

Over 5 minutes, `rx_crc_errors` on `enp2s0` jumps from 500 to 2300 while `enp1s0` stays unchanged; the corresponding switch port also logs rising FCS errors.

**Question:** What evidence is enough to conclude "cable enp2s0 is faulty"?

**Suggested answer:** Rising counters on both ends support a link-layer issue on that path, yet do not separate cable, connectors, optical module, NIC, switch port, or environment. Inspect DOM/PHY/FEC, link-flap events, and exact mapping; only after isolating via controlled swaps or testers can you conclude the exact faulty part.

### Exercise 5 — Reduced Bandwidth Yet HTTP Still 200

A 2 × 10Gb/s LAG loses one member. `/health` still returns 200; total traffic is ~8 Gb/s, yet request p99 climbs and queues build on the remaining port.

**Question:** Can you close the incident simply because HTTP returns 200?

**Suggested answer:** No. A passing health endpoint does not prove latency SLOs or sufficient capacity. Compare load, drops, retransmissions, p95/p99, error rates, and capacity headroom while running on one member; after remediation, confirm full bundle restoration and service quality recovery.

## 15. Diagnostic Report Template and Final Checklist

Illustrative report example—replace with real measurements:

```text
Incident: degraded server uplink
Time: 2026-12-08T09:20:30+07:00
Host: app-01 | logical interface: bond0 | mode: 802.3ad
Expected members: enp1s0 -> switch Eth1/1; enp2s0 -> Eth1/2
Observed: bond carrier UP; active aggregator 1 port; min_links=1
Member A: carrier UP; collecting/distributing per switch; counters increasing
Member B: carrier UP; switch LACP suspended; no user traffic increment
Client impact: 8/50 API requests timeout in same window
Evidence: host bond status, switch LACP/system-key mismatch log,
          per-port counters and client HTTP request IDs
Confirmed: LACP team reduced to one forwarding member
Not yet confirmed: reason for every API timeout
Next: reconcile LACP configuration, measure surviving port load/drop,
      collect gateway/app logs, validate changes after authorization
```

**Checklist when evaluating a troubled member:**

- [ ] Know the bonding/teaming mode, expected member count, port mapping, and switch topology.
- [ ] Record master state **and every member**: carrier, active slave/aggregator, selected/collecting/distributing.
- [ ] Inspect monitoring policies such as `miimon`, ARP monitoring, LACP timers, `min_links`, and primary selection if applicable.
- [ ] Collect aligned-window logs from host and switch, synchronized or annotated with clock offset.
- [ ] Compare deltas for CRC/FCS, errors/drops, carrier/link flaps, and actual utilization rather than cumulative counters alone.
- [ ] Verify VLAN, MTU, speed/duplex, optics, and LACP mode/key on both ends when carrier is up yet forwarding fails.
- [ ] Test real traffic from the right source: route, TCP, TLS, HTTP, and relevant flows across multiple attempts.
- [ ] Never judge whole-LAG health from one flow; account for hashing and flow direction if only a subset of flows fails.
- [ ] Capture evidence of application impact; never confuse "logical link up" with "service healthy."
- [ ] If running a failover test or config change, have authorized scope, baseline, abort criteria, and post-change verification.
- [ ] Separate **which member detected a fault**, **group-level impact**, and **confirmed vs. unconfirmed root cause** in the conclusion.

Bonding and teaming provide redundancy or load distribution, not a guarantee that any single-link failure will be invisible to applications. By correlating **physical NIC state → bonding/LACP member → switch forwarding → TCP/HTTP traffic**, you can determine whether the fault is carrier loss, LAG ineligibility, link-up forwarding failure, or degraded capacity on a surviving member—laying the groundwork for fixing the right cause and verifying recovery with data.
