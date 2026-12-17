# Diagnosing the DHCP Process, Lease Duration, and Re-allocation Failures

## Learning Objectives

In the **IP Configuration** chapter of the **NETWORK_TROUBLESHOOTING** module, a device may connect via Ethernet or Wi-Fi yet lack a suitable IP address. Users often report "the network drops after a few hours," "the machine gets `169.254.x.x`," or "it has an IP but cannot open websites." Those symptoms are **not enough** to conclude the DHCP server is broken: the fault may lie in the VLAN, relay, filters, scope, allocation policy, lease renewal, or the accompanying DNS/gateway options.

This lesson guides diagnosis from **symptoms → IP state → DHCP packets → lease timeline → client/relay/server logs** before changing configuration by guesswork. After this lesson, you will be able to:

- Explain the DHCPv4 **Discover → Offer → Request → ACK** cycle, as well as the roles of NAK, DECLINE, RELEASE, and INFORM.
- Calculate **T1, T2, and lease expiration** milestones, recognizing the difference between RENEWING and REBINDING.
- Collect address status, subnet mask, default gateway, DNS, DHCP server, and lease timestamps on Windows and Linux.
- Read packet captures and logs to see **which packet failed to appear at which point**, distinguishing client, switch/VLAN, relay, and DHCP server issues.
- Identify key differences among **DHCPv4, DHCPv6, SLAAC, and Router Advertisement**.
- Inspect using low-impact methods, preserving evidence before releasing/renewing, restarting services, or changing lease times.

## 1. Where Does DHCP Sit in the Connection Path?

**DHCPv4** provides IPv4 configuration to clients, including address, subnet mask, and options such as router, DNS, and lease duration. In a simple LAN, client and DHCP server may share a broadcast domain. In enterprise networks, the DHCP server is often on another subnet and a **DHCP relay** on the SVI/router forwards packets.

~~~text
DHCP Client         Switch/VLAN 20        Router/Relay         DHCP Server
    |                     |                    |                     |
    +--- DISCOVER ------->+------------------->+------ relay -------->|
    |<-- OFFER -----------+<-------------------+<---------------------+
    +--- REQUEST -------->+------------------->+-------------------->|
    |<-- ACK -------------+<-------------------+<---------------------+
    |                     |                    |                     |
    v                     v                    v                     v
  IP/prefix            Port/VLAN          giaddr, policy       Pool, lease DB
  gateway/DNS
~~~

The diagram shows only the logical flow; actual source/destination addresses and unicast/broadcast behavior depend on client state, broadcast flags, and relay mechanics. DHCPv4 uses UDP **port 68 on the client** and **port 67 on the server**.

Distinguish easily confused conclusions:

| Observation | What Can Be Stated | What Is Not Yet Proven |
| --- | --- | --- |
| NIC/Wi-Fi link is up | The corresponding link is active at measurement time | That DHCP or IP routing works |
| Client receives an IPv4 address | Client has an address; its origin must be checked | That DHCP issued it, options are right, or Internet is reachable |
| DHCP server sends DHCPOFFER | Server proposed a lease in a transaction | That the client received and applied the lease |
| Client receives DHCPACK, valid IPv4 config | DHCP assignment completed in that attempt | That DNS, gateway, TCP/TLS/HTTP all succeed |
| Machine shows `169.254.x.x` | Many systems use IPv4 link-local when no other usable address is available | That the DHCP server is definitely down |

Before investigating, record the client, switch port, SSID/BSSID if Wi-Fi, VLAN, MAC or client ID, UTC timestamp, current IPv4, subnet/prefix, gateway, DNS, DHCP server, error message, and whether other machines on the same network are affected.

## 2. DHCPv4 DORA and the Packets You Must Recognize

### 2.1. Four Lease Acquisition Steps

1. **DHCPDISCOVER:** a client without valid configuration searches for a DHCP server. The packet is usually broadcast in the client's VLAN and forwarded through a relay if present.
2. **DHCPOFFER:** one or more servers propose an address along with options. An offer does not prove the client will select it.
3. **DHCPREQUEST:** the client selects an offer and requests server confirmation. During SELECTING/REQUESTING, the packet is usually broadcast so servers know which server was chosen.
4. **DHCPACK:** the server confirms the lease and configuration. The client may check for address conflicts depending on OS and implementation, then applies the address.

~~~text
Client                                 DHCP server
  |--- DHCPDISCOVER  xid=0x1234 ---------->|
  |<---------- DHCPOFFER  xid=0x1234 ------|
  |--- DHCPREQUEST  xid=0x1234 ---------->|
  |<------------ DHCPACK  xid=0x1234 -----|
  |                                       |
  +---- BOUND: IP is leased --------------+
~~~

**Transaction ID (xid)** helps match packets belonging to the same DHCPv4 transaction. However, when tracking over longer periods, also record MAC/client identifier, server identifier, and timestamps to avoid correlating unrelated attempts merely by IP address.

### 2.2. Other Messages

| Message | Operational Meaning | Careful Interpretation |
| --- | --- | --- |
| **DHCPNAK** | Server rejects the address requested by client | Can be valid behavior when a client changes VLANs; check context |
| **DHCPDECLINE** | Client reports the offered IP shows signs of conflict | Not every OS generates DECLINE identically |
| **DHCPRELEASE** | Client actively returns a leased address | Disconnecting Wi-Fi or shutting down does not always send RELEASE |
| **DHCPINFORM** | Client already holding an IP requests additional config options | Not a new address-allocation flow |
| **DHCPREQUEST** | Used to select an offer, verify a prior IP, or renew depending on state | Do not assume REQUEST is always broadcast |

If a client moves from VLAN 10 to VLAN 20 and attempts to keep its old IP, DHCPNAK may be completely valid because the old IP does not belong to the new network. If the server fails to ACK a REQUEST during renewal, it is not yet known whether the server or the packet path failed.

### 2.3. DHCPv4 Options to Verify

| Option | Description | Likely Impact When Wrong |
| --- | --- | --- |
| **1** — Subnet Mask | IPv4 subnet mask | Host misidentifies on-link addresses |
| **3** — Router | Router/default gateway if supplied | Has IP but cannot reach other networks |
| **6** — DNS Servers | Resolver list | Has IP but cannot resolve hostnames |
| **50** — Requested IP | IP the client requests in certain states | May be an old IP that is no longer valid |
| **51** — Lease Time | IPv4 lease duration in seconds | Expiring without renewal can drop IPv4 |
| **53** — Message Type | DHCP message type | Distinguishes Offer, ACK, NAK, and states |
| **54** — Server Identifier | Identifies the server providing the message | Distinguishes original server from rogue/other server |
| **58** — Renewal Time (T1) | Time to begin renewal | Correlate timing of unicast REQUEST |
| **59** — Rebinding Time (T2) | Time to begin rebinding | Correlate broadcast REQUEST |
| **82** — Relay Agent Information | Source info added by relay per design | Policy/scope may depend on port, VLAN, or relay |

Not every DHCPACK contains every option. Save the actual options from the ACK and compare them against the configuration **currently used by the OS**. For example, if DNS in the ACK is right but a VPN overrides the resolver, name resolution failure is unlikely to be the DHCP server's fault.

## 3. A Lease Is Not Just "Received an IP"

In DHCPv4, a client holds an address for a server-granted duration. To avoid losing the address upon expiration, the client attempts to renew beforehand:

- **BOUND:** the lease is valid; the client uses the received configuration.
- **RENEWING, starting at T1:** the client typically sends a **unicast** DHCPREQUEST **to the server that issued the lease**.
- **REBINDING, starting at T2:** if not yet renewed, the client typically sends a **broadcast** DHCPREQUEST, allowing another eligible server to respond.
- **EXPIRED:** without a valid renewal before lease expiration, the client must stop using the leased address per protocol and return to discovering valid configuration.

If the server omits Option 58/59, common DHCPv4 defaults are **T1 = 50%** and **T2 = 87.5%** of the lease duration. If the server specifies valid T1/T2 values, use the actual values; exact execution timing may be affected by the client/OS and retry logic.

### 3.1. 8-Hour Example, Calculated in UTC

Suppose DHCPACK completes at **08:00 UTC**, lease = **28,800 seconds (8 hours)**, and the ACK sends no separate T1/T2:

| Phase | Expected Time | Measurement You Should See |
| --- | --- | --- |
| Lease starts | 08:00 | Client receives ACK and configures address |
| T1 = 4 hours | 12:00 | Unicast REQUEST to original DHCP server |
| T2 = 7 hours | 15:00 | If still no ACK, broadcast REQUEST/rebind |
| End of 8 hours | 16:00 | If unrenewed, leased address expires |

~~~text
08:00                      12:00                 15:00           16:00
  |----------- BOUND --------|---- RENEWING -------|-- REBINDING ---|
  ACK                       T1                     T2             Expired
              The client can still use a valid lease until expiration,
              unless it receives a NAK or another event invalidates it.
~~~

A new ACK at 12:05 updates the lease timestamps and parameters from that ACK, shifting the subsequent schedule. Not receiving an ACK at T1 **does not mean the client loses its IP at 12:00**; packets and state must be tracked up through T2/expiration.

### 3.2. Three Types of DHCPREQUEST to Distinguish

| State | Situation | Typical Transmission Type |
| --- | --- | --- |
| SELECTING / REQUESTING | Choosing a new offer | Broadcast REQUEST, typically with requested IP and server identifier |
| INIT-REBOOT | Rebooting and verifying a known IP | Broadcast REQUEST to confirm prior lease/address |
| RENEWING | Lease reaches T1 | Unicast REQUEST to lease-issuing server |
| REBINDING | Lease reaches T2 without ACK | Broadcast REQUEST so any eligible server can reply |

Therefore, if you capture only **broadcast** packets and miss a DHCPREQUEST at T1, you cannot conclude the client failed to renew. Inspect both unicast UDP 67/68 and DHCP client logs.

### 3.3. Be Careful with Clocks and Stale Leases

Record **Lease Obtained, Lease Expires, lease duration, UTC time, and clock source** together. If two hosts have clock skew, log ordering across relay/server/client may look wrong. When needed, supplement with relative timestamps from packet captures and transaction durations.

The address a client currently uses can also be a retained old lease after changing VLANs/VPNs; do not automatically infer "it has an IP so DHCP succeeded on the current network."

## 4. Gathering Data on Windows

On the failing client, identify the active adapter and save information **before** running release/renew:

~~~powershell
# UTC timestamp.
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# View DHCP Enabled, DHCP Server, Lease Obtained, Lease Expires,
# IPv4, subnet mask, gateway, DNS per adapter.
ipconfig /all

# IPv4 addresses and address origin.
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength, PrefixOrigin

# Read effective configuration and interface status.
Get-NetIPConfiguration
Get-NetAdapter | Select-Object Name, Status, LinkSpeed
~~~

`DHCP Enabled` set to Yes does not itself prove the most recent lease attempt succeeded. Inspect `DHCP Server`, `Lease Obtained`, `Lease Expires`, active addresses, and link status.

Windows DHCP client events may reside in **Event Viewer → Applications and Services Logs → Microsoft → Windows → DHCP-Client**, under the Admin or Operational channel depending on version. Where the log exists and you have read permission:

~~~powershell
Get-WinEvent -LogName 'Microsoft-Windows-Dhcp-Client/Admin' -MaxEvents 30 |
  Select-Object TimeCreated, Id, LevelDisplayName, Message
~~~

Read the full messages and timestamps; Event IDs can vary across versions. Look for failed renewals, NAKs, address conflicts, adapter errors, and successful allocations.

**Do not immediately run** `ipconfig /release` / `ipconfig /renew`: these are mutating operations that can drop VPN, RDP, or SSH sessions and disrupt users. Proceed only after collecting a baseline, having authorization, ensuring recovery access, and defining a clear test objective.

### 4.1. Recognizing 169.254.x.x

An IPv4 address in `169.254.0.0/16` is usually a **link-local** configuration applied when no valid DHCP IPv4 address is available (e.g., APIPA on Windows). It indicates the client is not using an expected DHCP address at the time of observation, for several possible reasons:

- Adapter has no link or Wi-Fi authentication is incomplete.
- Switch port is in the wrong VLAN; broadcasts cannot pass.
- DHCP relay/SVI is not forwarding Discover.
- Server pool is exhausted, policy denied it, or Offer/ACK was lost.
- Client DHCP service, driver, or local configuration failed.

Compare link status, VLAN, packet captures, and relay/server logs before concluding "the DHCP server is down."

## 5. Gathering Data on Linux

### 5.1. Interfaces Managed by NetworkManager

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -br link
ip -4 address
ip -4 route

# Replace enp3s0 with the actual failing interface.
nmcli device show enp3s0
nmcli -f DHCP4.OPTION device show enp3s0

journalctl -u NetworkManager --since "2026-12-08 02:00:00 UTC" \
  --until "2026-12-08 03:00:00 UTC"
~~~

`DHCP4.OPTION` output depends on NetworkManager, version, and current lease state. If the interface is not managed by NetworkManager, empty output is insufficient to say "no DHCP."

### 5.2. Interfaces Using systemd-networkd

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -4 address show dev enp3s0
ip -4 route
networkctl status enp3s0
journalctl -u systemd-networkd --since "2026-12-08 02:00:00 UTC"
~~~

Linux systems may use `dhclient`, `dhcpcd`, NetworkManager, systemd-networkd, or custom plugins. Lease files and field names depend on the software; do not assume one distro's lease file path applies everywhere. VMs/containers can receive IPs from the host/bridge/orchestrator without DHCP running inside the inspected network namespace.

### 5.3. Mutating Commands to Avoid in Initial Investigation

- `dhclient -r` can release the address and disrupt active network flows.
- Toggling interfaces down/up, restarting NetworkManager/systemd-networkd, or swapping profiles can erase state traces.
- Changing gateway, VLAN, or DNS directly on the client alters the test path and masks the root cause.
- Clearing the lease database, restarting the DHCP server, or changing lease duration can affect many clients.

Use these actions only in deliberate, authorized tests after capturing a baseline and establishing a recovery plan.

## 6. Packet Capture: Finding Which Packet Dropped at Which Segment

### 6.1. Choosing Capture Points

~~~text
Client A               Switch/VLAN         DHCP relay            DHCP server
   |--- Discover ---------->|----------------->|---------------------->|
   |<-- Offer --------------|<-----------------|<----------------------|
   |--- Request ----------->|----------------->|---------------------->|
   |<-- ACK ----------------|<-----------------|<----------------------|
   |                        |                  |                       |
Client capture        Port/VLAN log       giaddr/Option82       Pool/server log
~~~

- **Client capture:** does the client send Discover/Request and receive Offer/ACK/NAK?
- **Relay/SVI log or capture:** does broadcast reach the right VLAN, does the relay set the correct `giaddr`, which route does it take, and does it receive replies?
- **Server log:** which requests did the server receive, which scope was chosen, is there free pool space, are policies blocking, and are there ACK/NAK or failover changes?

If the server logs "ACK sent" while the client still lacks an IP, do not conclude the client is broken. Verify whether the ACK reached the relay and client, and whether the client rejected the address due to conflict/driver/stack issues.

### 6.2. Bounded Packet Capture Commands

Example on Linux, only after confirming the right interface and authorization to capture:

~~~bash
# Up to 20 seconds or 80 DHCPv4 packets; do not trigger a manual renew.
sudo timeout 20 tcpdump -ni enp3s0 -s 320 -c 80 -vv \
  'udp and (port 67 or port 68)'
~~~

In Wireshark, use display filter `dhcp` (older versions may use `bootp`) or filter UDP ports 67/68. During analysis, retain **xid, message type, client MAC/identifier, server identifier, requested IP, yiaddr, lease time, giaddr, option 82**, and timestamps.

**Seeing no packets in 20 seconds does not prove the protocol is broken:** a client in BOUND state may not be due for renewal. If a deliberate reproduction is needed, plan to minimize impact and avoid releasing/renewing on a remote host lacking an out-of-band access channel.

DHCP packets carry MACs, hostnames, client identifiers, vendor options, and internal network metadata; limit capture duration/size and protect pcap/log files according to policy.

### 6.3. Example DORA Packet Sequence

~~~text
02:00:00.000 Client  0.0.0.0:68 → 255.255.255.255:67
              DISCOVER xid=0x7b19, chaddr=02:00:00:00:20:51
02:00:00.012 Server/Relay → Client
              OFFER xid=0x7b19, yiaddr=192.168.20.51,
              server-id=192.168.100.10, lease=28800s
02:00:00.020 Client → broadcast
              REQUEST xid=0x7b19, requested-ip=192.168.20.51
02:00:00.032 Server/Relay → Client
              ACK xid=0x7b19, yiaddr=192.168.20.51,
              mask=255.255.255.0, gateway=192.168.20.1,
              DNS=192.168.100.53, lease=28800s
~~~

This is **illustrative data**, not a real capture. If the ACK is accepted by the client and the address appears in the OS, lease acquisition has evidence of succeeding for that transaction. However, this result does not confirm IP routing, DNS, TCP, TLS, or HTTP.

### 6.4. Inference Table When Packets Are Missing

| Evidence at Probe Point | Competing Hypotheses | Next Test |
| --- | --- | --- |
| Client sends no Discover in a new transaction | DHCP client not running, wrong NIC, interface down, or wrong capture | Check driver, DHCP client logs, link, adapter/namespace |
| Client sends Discover, sees no Offer | VLAN/relay not forwarding, server didn't receive, pool/policy error, Offer lost in transit | Compare client–relay–server for same xid |
| Server sees Discover and sends Offer, client sees nothing | Relay, ACL, snooping, broadcast flag, return path | Capture near relay and client |
| Client receives Offer but does not Request | Chose another Offer, state change, client rejected options | Check multiple Offers and client logs |
| Client Requests but receives no ACK | Server NAK, Request lost, ACK filtered | Check server logs, NAK, and ACK path |
| ACK reaches client but OS does not use IP | Address conflict, client stack/driver, interface state change | DHCP client logs, ARP conflict/DECLINE |
| ACK and IP valid, no Internet | Gateway, DNS, route, firewall, or upstream service | Measure layer by layer from IP to HTTP |

Never deduce a single root cause from one row of the table; multiple possibilities always explain a given symptom.

## 7. DHCP Relay, VLAN, and Address Pool

### 7.1. Relay and `giaddr`

Broadcast DHCPDISCOVER packets normally **do not cross routers on their own**. If the server sits outside the client's subnet, a relay on the SVI/router forwards requests and typically populates `giaddr` so the server identifies the right subnet.

Points to check:

1. Port/SSID belongs to the right VLAN; the SVI/relay interface for that VLAN is active.
2. Relay/`ip helper` configuration points to authorized DHCP servers, and both forward and return paths to the server work.
3. Firewalls/ACLs permit DHCP traffic across the relevant hops; DHCP snooping does not block legitimate replies.
4. `giaddr` and Option 82 (if used) lead the server to select the right scope and policy.
5. The corresponding DHCP scope is enabled, has free pool capacity, proper reservations/exclusions, and no conflicts.
6. Server HA/failover state is healthy, with synchronized lease DB and allocation policies.

**One VLAN getting addresses while another VLAN does not** raises priority for investigating that failing VLAN's relay/SVI/scope/policy. There is no basis yet to restart the shared DHCP server.

### 7.2. Pool Exhaustion and IP Conflicts

When a pool runs out of available addresses, new clients may receive no Offer while clients with active leases continue operating. Inspect scope size, active leases, reservations/exclusions, conflicts, lease duration, and continuously appearing new client IDs.

If a client detects a duplicate address, some implementations send DHCPDECLINE or log a conflict. Cross-check the address and MAC against the device holding the IP, the DHCP lease DB, and ARP packet captures. **Do not bulk-delete leases** to "free up IPs": that risks issuing duplicate addresses and destroys evidence.

### 7.3. Two DHCP Servers Returning Different Configurations

Multiple DHCPOFFERs do not automatically prove a rogue DHCP server: the network may intentionally deploy redundant or split servers. If two Offers supply different gateways/DNS, inspect Option 54, source MAC/IP, relay info, scopes, and the authorized server list. DHCP snooping, ACLs, or HA policies may be meant to restrict unauthorized servers; do not disable protections on a hunch.

## 8. Characteristics of DHCPv6 and Router Advertisement

**DHCPv6** uses UDP port **546** on the client and **547** on the server/relay. The common allocation cycle differs from DHCPv4:

~~~text
DHCPv6 client                     DHCPv6 server
    |--- SOLICIT ---------------------->|
    |<---------------- ADVERTISE -------|
    |--- REQUEST --------------------->|
    |<------------------- REPLY --------|
    |--- RENEW ----------------------->|
    |<------------------- REPLY --------|
    |--- REBIND if needed ------------->|
~~~

Some deployments support Rapid Commit with `SOLICIT → REPLY`. DHCPv6 uses identifiers such as **DUID/IAID**; T1/T2, preferred lifetime, and valid lifetime for IPv6 addresses differ from DHCPv4 options, so DHCPv4 ratios and definitions should not be applied mechanically.

**The IPv6 default router usually comes from Router Advertisement (RA)**, not from DHCPv6 the way DHCPv4 supplies Option 3. Clients may self-generate addresses using **SLAAC**, obtain configuration from DHCPv6, or combine both. DNS may come from RDNSS in RA or from DHCPv6; behavior depends on OS and configuration.

If a machine has `fe80::/10` link-local but lacks a global/ULA IPv6 address as designed, check RA, prefix, DHCPv6, and ICMPv6 policy. If it has an address but lacks a default route, check **RA and routes** instead of hunting for a DHCPv4-style Router option in DHCPv6.

Linux:

~~~bash
ip -6 address
ip -6 route
ip -6 neigh
~~~

Windows PowerShell:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress -AddressFamily IPv6
~~~

Bounded capture:

~~~bash
sudo timeout 20 tcpdump -ni enp3s0 -c 80 -s 320 \
  'icmp6 or (udp and (port 546 or port 547))'
~~~

Do not block all ICMPv6 or RA to "force DHCPv6 to assign a gateway"; ND and IPv6 path operation rely on essential ICMPv6 messages.

## 9. Low-Impact Isolation Workflow

**Step 1 — Confirm the situation.** Record client, MAC/client ID, link, interface, VLAN/SSID, UTC timestamp, current IP, DHCP enabled, lease obtained/expires, and blast radius. Check whether other hosts on the same VLAN or only one adapter is failing.

**Step 2 — Save evidence before making changes.** Save config output, DHCP client logs, relay/server logs, available lease counts, and events around failure time. Do not release/renew or restart to "refresh."

**Step 3 — Build the lease timeline.** From ACK and duration, compute T1/T2/expiration; check whether the client sent REQUEST at each milestone and received ACK/NAK. If connectivity dropped before T1, do not treat lease expiry as the primary suspect without checking Wi-Fi/VLAN/DNS/TCP.

**Step 4 — Pick the right capture points.** If ACK is missing at the client, compare packets with the same xid at the relay/server. If no Discover exists, inspect the interface and DHCP client; if the server issues no Offer, check pool/policy and the request path.

**Step 5 — Verify post-lease configuration.** If the client received an ACK, verify actual IP/prefix/gateway/DNS, next-hop/routes, DNS queries, TCP to the service, and TLS/HTTP. Do not edit DHCP scopes when the fault is a TLS certificate or an application returning 503.

**Step 6 — Controlled intervention if needed.** When evidence points to scope/relay/firewall/policy, record old config, affected devices, success criteria, and rollback. Test on an appropriate canary if possible, verify renewal and IP conflict risk, and only then roll out broadly.

## 10. Practice Scenarios

### Scenario A — Client Has `169.254.x.x`

**Observation:** a laptop has link up and gets `169.254.33.77/16` instead of `192.168.20.x/24`. All three laptops on VLAN 20 fail identically, while VLAN 10 still works.

**Priority hypothesis:** relay/SVI/scope or policy along VLAN 20 rather than an isolated fault on one client. **Next measurement:** check Discover on the clients, SVI 20 relay logs, `giaddr`, ACL/snooping, and the VLAN 20 pool. Do not conclude the shared server is broken without checking whether packets reach the server.

### Scenario B — 8-Hour Lease, Connectivity Drops Exactly at Expiration

~~~text
08:00 UTC — DHCPACK, 8h lease
12:00 UTC — client unicast REQUEST, no ACK
15:00 UTC — client broadcast REQUEST, no ACK
16:00 UTC — lease expires, client stops using leased IP
~~~

**Observation:** renewals were attempted, but no ACK reached the client. **Hypotheses:** server did not receive REQUEST, relay/route/ACL blocked one or both directions, or server failed to process it. **Next step:** compare same client ID, server identifier address, and timestamps across client/relay/server; verify both unicast and broadcast paths. Increasing lease time only delays the symptom without fixing the cause.

### Scenario C — Switched VLANs Then Received DHCPNAK

A machine previously used `192.168.10.50/24` on VLAN 10. After moving to VLAN 20, the client tried confirming the old address and the server replied NAK; the client then ran DORA and got `192.168.20.50/24` with a new gateway.

**Interpretation:** NAK can be **by design** when the old address is no longer valid on the new network. Do not log "server error" solely because NAK occurred. If service access still fails, check VLAN 20, gateway, DNS, and policy.

### Scenario D — Has IP, DNS Does Not Work

DHCPACK issued:

~~~text
IPv4: 192.168.40.25/24
Gateway: 192.168.40.1
DNS: 192.168.90.53
Lease time: 28800 seconds
~~~

The client reaches services by IP but fails by hostname. **Competing hypotheses:** wrong DNS option, unreachable resolver, name missing from zone, or resolver overridden by VPN/policy. **Test:** compare Option 6 in ACK against the OS's active resolver, test route and DNS query to the resolver, and only then consider modifying the scope.

### Scenario E — Offer Sent by Server, Never Reaches Client

Server logs DHCPOFFER with `yiaddr=192.168.50.65`; client capture shows no Offer. **Do not conclude:** client DHCP is broken. Inspect flow across relay/switch, DHCP snooping trusted ports, broadcast flags, destination MAC, and exact VLAN.

### Scenario F — Two Servers Return Different Offers

Server A proposes gateway `192.168.60.1`; server B proposes `192.168.99.1`. The client picks B. **Observed:** two different offers and one selected. **Unconfirmed:** whether B is a rogue DHCP server or a misconfigured backup server. Verify the authorized server list, Option 54, relay information, scope/policy, and administrative logs before shutting down a server or altering switch security policy.

## 11. DHCP Diagnostic Log Template

~~~text
Incident ID / recorder:
UTC timestamp, symptom start time:
Client ID / MAC / OS / adapter (protect identifying data):
VLAN / SSID / switch port / link state:
Active IP/prefix, address source, gateway, DNS:
DHCP Enabled / DHCP server identifier:
Lease Obtained / Lease Expires / duration:
T1 and T2 per ACK or noted defaults:
Exact error, client log messages:
Discover xid / Offer xid / Request xid / ACK/NAK:
Requested IP / yiaddr / giaddr / Option 82 if any:
Capture points, timeframe, and observed packets:
Relay logs: received/forwarded/dropped and policy:
Server logs: scope, free pool, lease, reservation, failover:
Timestamped observations E1/E2/E3:
Hypotheses H1/H2 and disconfirming evidence:
Lowest-impact next test:
Change made / rollback / post-change verification:
Conclusion and limitations:
~~~

Example of an appropriately scoped conclusion:

> Client A's lease expired at 16:00 UTC. Client-side packet capture recorded DHCPREQUEST at T1 and T2 with no DHCPACK. There is not yet sufficient evidence to conclude the DHCP server failed to process them; compare the same client ID and timestamps at the relay/server to see where REQUEST or ACK stopped.

Do not write "DHCP server down" purely from a `169.254.x.x` symptom or a single renew timeout. One machine getting an ACK also does not prove every VLAN is served properly.

## 12. Self-Assessment Exercises with Answers

### Exercise 1 — Calculate Renewal Milestones

DHCPACK at **09:00 UTC**, **12-hour** lease, no T1/T2 in ACK. Expected milestones?

**Answer:** T1 = 6 hours, at **15:00 UTC**; T2 = 10.5 hours, at **19:30 UTC**; lease expires at **21:00 UTC**. If a renewal ACK arrives, recalculate schedule from the new lease.

### Exercise 2 — Does Offer Mean Allocation Completed?

Server logs show Offer sent, yet the client has no IP. What do you conclude?

**Answer:** Offer shows the server proposed an address; there is no proof the client received/selected the Offer or received ACK. Capture packets with matching xid and client identifier on both ends and inspect Request/ACK/NAK logs.

### Exercise 3 — No Broadcast REQUEST Seen at T1

A technician filtered only broadcast packets and saw no REQUEST at T1. Is the client definitely not renewing?

**Answer:** no. During RENEWING, REQUEST is usually **unicast** to the original server. Capture UDP 67/68 for both transmission types and check client/server logs.

### Exercise 4 — DHCPNAK After Switching VLANs

A client switches VLANs, requests its old address, receives a NAK, and then completes DORA in the new subnet. Does DHCPNAK prove a server error?

**Answer:** no. NAK can be a valid response when the old address no longer belongs to the appropriate subnet. Check the new gateway/DNS/policy if access still fails.

### Exercise 5 — Pool Exhausted

The server reports a scope has run out of IPs. Should you delete all leases and restart the DHCP server?

**Answer:** not yet. Inspect active leases, reservations, exclusions, conflicts, client count, and scope design. Deleting leases risks duplicate assignment and destroys evidence; pool/lease changes require planning.

### Exercise 6 — IPv6 Has an Address but No Default Route

A client gets an IPv6 address via DHCPv6 but lacks an IPv6 default gateway. What should you inspect?

**Answer:** inspect **Router Advertisement**, router lifetime, IPv6 routes, and ICMPv6 policy. DHCPv6 does not provide a default router in the style of DHCPv4 Option 3.

### Exercise 7 — One VLAN Fails

DHCP works for VLAN 10, while VLAN 30 repeatedly gets no Offer. What initial step is more effective than restarting the server?

**Answer:** inspect VLAN/SVI/relay, helper, `giaddr`, ACL/snooping, and the VLAN 30 scope; compare client Discover against relay/server logs. The server may be completely healthy while only VLAN 30's forwarding path is broken.

## 13. Pre-Change Diagnostic Checklist

- [ ] Confirmed correct client/interface/VLAN and blast radius in UTC timestamps.
- [ ] Saved link state, DHCP enabled, IP/prefix, gateway, DNS, server identifier, and lease time.
- [ ] Distinguished DHCPv4, static IPv4, link-local IPv4, and IPv6 mechanisms.
- [ ] Understood DORA, NAK/DECLINE, and state-dependent DHCPREQUEST forms.
- [ ] Calculated T1/T2/expiration from ACK, without confusing T1 with IP expiration time.
- [ ] Correlated packets by xid/client ID across client, relay, and DHCP server when needed.
- [ ] Checked VLAN, relay/giaddr/Option 82, ACL/DHCP snooping, and server pool/policy.
- [ ] Checked HA/failover status, reservation/lease conflicts, or rogue servers if indicated.
- [ ] For IPv6, checked RA/SLAAC/DHCPv6 and UDP 546/547, without confusing RA default router with DHCPv6.
- [ ] Avoided releasing/renewing, restarting, or changing network-wide scopes/leases before saving evidence.
- [ ] Once IP is present, separately checked routes, DNS, TCP, TLS, and HTTP if symptoms persist.
- [ ] Conclusion clearly states **what was measured, what remains unproven, and what test comes next**.

**Core takeaway:** DHCP is a cycle of **allocating and maintaining leases**, not a one-time IP assignment. By understanding DORA, T1/T2, RENEWING/REBINDING mechanics, and the client–relay–server path, you can pinpoint the exact missing packet and separate DHCP failures from network, DNS, or application failures. Evidence, timestamps, and controlled tests are far more reliable than lengthening leases or restarting services by guesswork.
