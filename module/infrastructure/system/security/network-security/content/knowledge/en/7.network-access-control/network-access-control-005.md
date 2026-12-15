# Host Firewall: Controlling Network Access at Servers and Endpoints

## 1. What Is a Host Firewall?

A **host firewall** (*host-based firewall*) is a network connection filtering mechanism deployed directly on a server, workstation, virtual machine, or endpoint device. It enforces policy on **inbound**, **outbound**, and in certain specialized roles **forwarded** traffic crossing that machine. Conditions typically include IP address, protocol, port, network interface, connection state, or application identity if supported by the platform.

This is the **Host firewall** lesson in the **Network access control** chapter of the **SECURITY_NETWORK_SECURITY** module. The topic connects directly to network segmentation, perimeter firewalls, VPNs, connection authentication, IDS/IPS, traffic monitoring, and defense-in-depth architectural design. A system protected by a network firewall still needs a host firewall to restrict unwanted connections from internal networks or less-controlled access paths.

**Typical scenario:** a web server needs to accept HTTPS from a reverse proxy and SSH from the management network. If the server accidentally binds a database port on all interfaces, a host firewall can help block unapproved access to that port even before the application configuration is fixed.

After this lesson, you will be able to:

- Distinguish host firewalls, network firewalls, listening socket configurations, and application authentication.
- Explain inbound, outbound, forwarded traffic, stateful filtering, and default deny.
- Design rules around business needs and verify effectiveness from the right source locations.
- Read basic configurations on Linux and Windows without disrupting services.
- Relate host firewalls to VMs, containers, cloud, VPNs, logging, and network troubleshooting.

## 2. Position in the Defense-in-Depth Model

~~~mermaid
flowchart LR
    Client[Client] --> NetFW[Network firewall / ACL]
    NetFW --> HostFW[Host firewall on target machine]
    HostFW --> Socket[TCP or UDP socket]
    Socket --> App[Application]
    App -. Response .-> HostFW
~~~

A connection reaching a server must **simultaneously** satisfy routing conditions, network rules, host rules, service state, and application permissions. Opening a port on a host firewall does not automatically make a service listen. Conversely, a service listening on a public address is not necessarily reachable if an upstream or local control blocks packets.

| Mechanism | Typical Location | Function | What Cannot Be Concluded From It Alone |
| --- | --- | --- | --- |
| Route table | Router, host, VPC/VNet | Chooses next hop/path | Having a route does not guarantee reachability |
| Network firewall/ACL | Perimeter or between zones | Permits/blocks flows across a control point | Does not ensure all internal traffic passes through it |
| **Host firewall** | Receiving or sending machine | Directly filters the machine's flows | Does not replace authentication, patching, or business-logic controls |
| Socket bind | Application process | Selects listening IP and port | Cannot enforce all source-network policies |
| AuthN/AuthZ | Application, proxy, identity | Decides who may use functions | Does not replace L3/L4 connection controls |

### 2.1. Traffic Flow Directions

- **Inbound:** connections from the network to a socket/service **on the host itself**, e.g., TCP/443 from a reverse proxy to a web server.
- **Outbound:** traffic **initiated by the host** onto the network, e.g., the server calling an API over TCP/443 or querying DNS.
- **Forwarded:** traffic **forwarded by the host** across interfaces/networks; common when a host acts as a router, gateway, VPN server, container host, or bridge.
- **Loopback:** internal traffic between processes on the same host, typically via `127.0.0.1` or `::1`. Misblocking loopback can break local applications.

On Linux, input, output, and forward paths are processed at different hooks/chains. Traffic destined for a container with NAT-published ports sometimes traverses the forwarding path, so you cannot assume every packet heading to a container is governed by a standard input rule.

### 2.2. Relation to the OSI Model

Traditional host firewalls typically inspect source/destination IPs at **Layer 3**, TCP/UDP and ports at **Layer 4**, plus interfaces and flow state. Some products add rules by process, user, network profile, or identity. Detecting application attacks, filtering HTTP content, or authenticating accounts is not built into every host firewall by default.

## 3. What Makes Up a Host Firewall Rule?

| Attribute | Example | Meaning |
| --- | --- | --- |
| Direction | Inbound / Outbound | Traffic direction relative to the host |
| Source IP/prefix | `192.0.2.0/24` | Permitted source; may change after NAT |
| Destination IP | Server address | Receiving or target address |
| Protocol | TCP, UDP, ICMP, ICMPv6 | Protocol evaluated |
| Port | TCP/22, TCP/443, UDP/53 | Service port; does not apply identically across all protocols |
| Interface/zone/profile | Management NIC, Domain, Public | Scope where policy takes effect |
| Connection state | `new`, `established`, `related`, `invalid` | Tracked connection state |
| Action | Allow, Drop, Reject | Permits or denies packets |
| Logging | Log deny | Records evidence for monitoring and diagnostics |

The ranges **192.0.2.0/24**, **198.51.100.0/24**, and **203.0.113.0/24** in this lesson belong to documentation-reserved blocks per RFC 5737. They are illustrative only; in hands-on practice, replace them with lab addresses under your administration.

### 3.1. Allow, Drop, and Reject

**Allow/Accept** lets a packet pass an inspection point; **Drop** discards the packet usually without reply; **Reject** denies with an appropriate error response when supported by the platform. **Log** may be a separate action and does not inherently replace an allow or block decision.

There is no universal rule that an allow command always overrides a deny command across all operating systems. The final outcome depends on **evaluation order, hooks, priorities, chains, profiles, and centralized management policies**. When multiple firewall managers run concurrently, inspect the actual packet processing path.

### 3.2. Stateful and Stateless Filtering

A **stateless firewall** evaluates each packet by IP, protocol, and port fields without necessarily tracking session state. A **stateful firewall** tracks flows and can recognize return packets belonging to an already-allowed connection. Linux commonly uses **conntrack** for this.

For example, a client opens a TCP connection to server port 443. The initial packet is evaluated as a new request; if accepted, subsequent packets in that flow are recognized via the state table. The server does not need to open the entire dynamic client port range to every source just to send replies.

| Common State | Interpretation |
| --- | --- |
| `new` | Newly observed flow; does not imply the application has authenticated |
| `established` | Packet belongs to a flow with existing tracked state |
| `related` | Packet associated with another flow, such as certain valid ICMP errors |
| `invalid` | Cannot be validly matched to tracked state; usually dropped |

UDP has no handshake like TCP. For UDP, state is inferred from packets and timeouts rather than a TCP-like “UDP connection.” Even when stateful, a firewall still does not know whether a user has logged into the application.

## 4. Default Deny and Least-Privilege Policies

**Default deny** means traffic not matching an explicit required allow rule is rejected. For servers, denying inbound by default and opening only needed services is generally good practice. Outbound requires business-need analysis: a host may need DNS, time sync, package updates, monitoring services, and approved APIs.

An illustrative baseline for a web server:

| Direction | Source → Destination | Protocol | Decision | Purpose |
| --- | --- | --- | --- | --- |
| Inbound | Proxy subnet → Web host | TCP/443 | Allow | Receive HTTPS from proxy |
| Inbound | Management subnet → Web host | TCP/22 | Allow | SSH administration |
| Inbound | Other sources → SSH | TCP/22 | Deny | Restrict management port |
| Inbound | Other sources → DB port on Web host | TCP/5432 | Deny | Prevent unintended DB exposure |
| Outbound | Web host → Internal resolver | UDP/TCP 53 | Allow as needed | Name resolution |
| Outbound | Web host → Approved API | TCP/443 | Allow | Dependent service calls |
| Bidirectional | Unapproved traffic | Per scope | Deny | Shrink connection surface |

To implement the policy:

1. **Inventory services and owners.** Identify which interfaces and ports applications listen on, and which networks need access.
2. **List bidirectional flows.** Pay special attention to DNS, NTP, telemetry, VPN, updates, and database connections.
3. **Segment sources/destinations.** Allow only management subnets to admin ports, proxies to apps, and apps to appropriate DBs.
4. **Preserve safe management access.** Ensure fallback console access and a rollback plan before applying default-drop to remote servers.
5. **Cover IPv4 and IPv6.** A rule matching IPv4 does not automatically restrict IPv6 equivalently.
6. **Keep essential ICMP/ICMPv6.** Blocking all control messages can break Path MTU Discovery and IPv6 Neighbor Discovery.
7. **Test, then monitor.** Verify authorized sources succeed, unauthorized sources are blocked, and track changes over time.

No fixed rule set fits every host. A workstation, public VM, internal server, and VPN gateway have very different access profiles.

## 5. Host Firewalls on Linux

Linux commonly uses **Netfilter** in the kernel. Common management tools:

| Tool | Function |
| --- | --- |
| `nftables` / `nft` | Creates tables, chains, rules, and processes via Netfilter hooks |
| `iptables` | Traditional interface, which may run on an nftables compatibility backend |
| `UFW` | Simplified interface for managing firewalls on several distributions |
| `firewalld` | Manages firewalls using zones and services |
| `conntrack` | Tracks flow state when supported/installed |

Multiple tools can interact with the same kernel mechanism. Avoid running overlapping rule managers without knowing which one is authoritative. Do not conclude “the firewall is off” just because one utility reports inactive.

### 5.1. Read-Only Inspection Commands

~~~bash
# View IP addresses and routes on the host
ip -br address
ip route
ip -6 route

# View listening sockets and processes with sufficient privileges
ss -lntup

# Inspect the full nftables ruleset (if used)
sudo nft list ruleset

# Inspect UFW (if used)
sudo ufw status verbose

# Inspect firewalld (if used)
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all
~~~

**Required correlation:** seeing port 443 in the socket list does not guarantee remote packets can enter. Conversely, seeing an allow rule for TCP/443 does not prove a process is listening on that port.

### 5.2. Lab `nftables` Policy Example

The snippet below is for **reading and testing on a VM with console access**, not for verbatim production deployment. It sets a **drop policy on inbound**; if the machine is managed remotely without a rule for your source, your SSH session can be locked out. The IPs are documentation addresses.

~~~nft
table inet host_example {
    chain input {
        type filter hook input priority 0; policy drop;

        # Host-internal communication
        iifname "lo" accept

        # Data for tracked flows
        ct state established,related accept
        ct state invalid drop

        # Essential ICMP/ICMPv6: broadly allowed here for lab visibility
        ip protocol icmp accept
        meta l4proto ipv6-icmp accept

        # SSH from management subnet
        ip saddr 192.0.2.0/24 tcp dport 22 accept

        # HTTPS from reverse proxy subnet
        ip saddr 198.51.100.0/24 tcp dport 443 accept
    }
}
~~~

Explanation:

- **inet** allows a shared table for IPv4/IPv6; rules with **`ip saddr`** here match only IPv4.
- **input** evaluates packets destined for local sockets on the host; **forward** and **output** are not defined in this example.
- **policy drop** discards remaining packets in this chain.
- **ct state established,related** permits tracked return or related flows.
- The ICMP/ICMPv6 rules here favor illustration; production requires monitoring and rate-limiting policies while retaining essential messages.

This example does not yet account for DHCP, host-specific IPv6 Router Advertisements, containers, DNS, logging, rate limiting, or VPNs. An `accept` verdict in one chain **does not necessarily bypass** other active chains/hooks. When deploying, inspect the complete ruleset and test with live traffic.

### 5.3. UFW Illustration

On a lab host managed with UFW, a rule restricting SSH by source might look like:

~~~bash
# Lab only, after confirming the exact management subnet
sudo ufw allow from 192.0.2.0/24 to any port 22 proto tcp

# Check existing rules and display order
sudo ufw status numbered
~~~

Before enabling UFW, changing default policies, or deleting rules, have console/rollback ready and verify whether IPv6 is managed. Adding an allow rule **does not prove** other sources are blocked, as behavior still depends on existing rules.

## 6. Host Firewalls on Windows

**Microsoft Defender Firewall** uses the Windows Filtering Platform and typically separates **Domain**, **Private**, and **Public** profiles. Policies may be pushed via Group Policy or endpoint management; local settings are not always the final authority.

Read-only PowerShell commands:

~~~powershell
# View status and default actions of each profile
Get-NetFirewallProfile |
    Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# View enabled inbound rules
Get-NetFirewallRule -Direction Inbound -Enabled True |
    Select-Object DisplayName, Action, Profile

# Listening TCP ports
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Example **on a lab machine you administer** allowing a test app on TCP/8443 from the management subnet under the Domain profile:

~~~powershell
New-NetFirewallRule -DisplayName "Lab Web from management" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8443 -RemoteAddress 192.0.2.0/24 -Profile Domain
~~~

This rule only applies if the machine is currently on the matching profile and is not overridden by a higher-priority block policy. Windows also supports binding certain rules to a program path or service. To verify, test from an authorized client **and** an out-of-scope client.

## 7. VMs, Cloud, Containers, and VPNs

### 7.1. Cloud Security Groups Do Not Replace Host Firewalls

Clouds typically have route tables, security groups, network ACLs, managed firewalls, and policies attached to network resources. Their semantics differ by provider, especially regarding statefulness, precedence, and attachment points. The host firewall still runs inside the VM's operating system.

~~~text
Access source
  |
  +--> Routes and cloud firewall / security group
          |
          +--> Subnet ACL / Network firewall (if present)
                  |
                  +--> Host firewall inside VM
                          |
                          +--> Listening service
                                  |
                                  +--> Application authN/authZ
~~~

When access fails, identify the exact blocking layer instead of opening all layers simultaneously “just to test quickly.” Note that NAT or reverse proxies can make the source IP seen by the host differ from the original client; rules must match the real source visible at the inspection point.

### 7.2. Containers and Kubernetes

Docker typically implements port publishing, NAT, and forwarding via host networking mechanisms. Connections to a published port may not traverse the normal `input` chain the way connections to a host process do. In particular, with certain Docker/UFW setups, UFW policies may not govern published ports the way an administrator expects.

Kubernetes **NetworkPolicy** primarily governs pod connections when supported by the CNI plugin; it does not replace node host firewalls. With `hostNetwork` pods, ingress, services, overlay networks, and VPNs, trace the exact packet path, where NAT occurs, and which hooks process the traffic.

### 7.3. VPNs and Administrative Control

A VPN establishes a connection path and can protect traffic in transit, yet **a VPN does not automatically grant access** to every internal service. Once a user or device connects to the VPN, host firewalls can still restrict tunnel source IPs and allowed ports.

For example, administrators must authenticate to the VPN, receive an IP only in the management subnet, and only then connect via SSH/RDP to authorized hosts. Application access still requires separate authentication and logging.

## 8. Safe Host Firewall Deployment Process

Suppose a system has a web server, reverse proxy, and database across three zones. Follow this process:

1. **Identify assets and services.** Inventory IPv4/IPv6 addresses, interfaces, listening ports, owners, and required flows.
2. **Trace packet paths.** Map bidirectional routes, VPN, NAT, proxies, cloud rules, and every packet-filtering point.
3. **Define a baseline.** Write a table of source, destination, protocol/port, direction, permitted groups, and rule lifetimes.
4. **Choose default policies.** For inbound, prefer denying outside an allowlist; for outbound, choose restriction levels fitting business needs.
5. **Keep a recovery channel.** Test on staging/lab, prepare out-of-band console and rollback before applying to remote machines.
6. **Test both allow and deny.** Run tests from allowed and denied sources, covering TCP/UDP and IPv4/IPv6 where relevant.
7. **Monitor and manage changes.** Record change timestamps, rationale, owner, deny logs, and review periods.

### 8.1. Test Matrix

| Test | Source | Destination | Expected Result |
| --- | --- | --- | --- |
| Valid SSH | Admin workstation | Server TCP/22 | Allowed |
| Out-of-scope SSH | Another client authorized for testing | Server TCP/22 | Blocked |
| Valid HTTPS | Reverse proxy | Server TCP/443 | Allowed |
| Out-of-scope HTTPS | Client on different network | Server TCP/443 | Blocked if proxy-only |
| Host DNS | Server | Resolver UDP/TCP 53 | Works when permitted |
| Database connection | Web server | DB exact IP:port | Works if DB also permits |
| Admin IPv6 | IPv6 client | Server TCP/22 | Blocked if IPv6 is not required |

Example checks **from an authorized test machine**, after replacing documentation addresses with real lab IPs:

~~~bash
# Test TCP connection establishment only
nc -vz -w 3 192.0.2.10 22
nc -vz -w 3 192.0.2.10 443

# Path diagnostics, if the tool is available
traceroute -n 192.0.2.10
~~~

A successful TCP connection does not prove TLS, SSH, or the application is secure. Testing from one source also does not prove access behavior from every source: rules may be scoped by subnet, interface, profile, or schedule.

## 9. Logging, Monitoring, and Anomaly Detection

Firewall logs can provide timestamp, source/destination IP, protocol, port, allow/deny action, interface, and rule reference. Granularity depends on platform and configuration.

~~~text
time=2026-11-28T09:10:00Z host=web-lab
direction=inbound src=203.0.113.25 dst=192.0.2.10
proto=tcp dport=22 action=DROP rule=ssh-management-only
~~~

The example shows the host blocking an SSH attempt from outside the management subnet. This signals that **the policy is enforcing**; a single log entry alone cannot establish an attack. To identify suspicious events, correlate repetition rate, source, authorized test schedules, VPN logs, login logs, IDS/IPS, and service behavior.

Enable logging on critical deny events, rate-limit log writes to prevent disk exhaustion, synchronize clocks, and collect logs centrally. You do not need to log every packet on every rule. Absence of `DROP` logs **does not prove** no packets were blocked: many rules do not have logging enabled.

## 10. Diagnosing Non-Working Connections

~~~mermaid
flowchart TD
    A[Connection fails] --> B{Service listening on right IP and port?}
    B -->|No| C[Check process, bind address, service health]
    B -->|Yes| D{DNS, routes, and network path valid?}
    D -->|No| E[Check DNS, subnet, route, VPN]
    D -->|Yes| F{Packets reach the host?}
    F -->|No| G[Check cloud rules, network firewall, ACLs]
    F -->|Yes| H{Host firewall blocking?}
    H -->|Yes| I[Check source, direction, profile, state, IPv4/IPv6]
    H -->|No| J[Check TLS, auth, application, and return path]
~~~

**Common failure patterns:**

- **Works from network A but not B:** differences in source rules, NAT, profile/zone, routes, or network firewalls.
- **Service listens only on `127.0.0.1` or `::1`:** socket accepts only loopback; even if host firewall inbound permits traffic, remote access fails.
- **IPv4 works, IPv6 fails:** missing IPv6 rules, routes, binds, AAAA DNS records, or essential ICMPv6 messages.
- **Small packets pass, large packets hang:** check MTU and Path MTU Discovery; over-filtering ICMP can break it.
- **TCP connects, application fails:** inspect TLS handshake, certificates, authentication, proxies, and return paths.
- **Docker publishes a port yet bypasses input rules:** check NAT/forward hooks and rules installed by the container runtime.
- **Locked out of SSH/RDP after policy change:** use the prepared console/rollback channel rather than blindly disabling other defense layers.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “With a perimeter firewall, no host firewall is needed.” | A host firewall protects the machine directly, even for internal traffic that bypasses the perimeter firewall. |
| “Opening TCP/443 means HTTPS is working.” | Must have a listening service, valid TLS, routes, and application controls. |
| “Blocking inbound is enough for every host.” | Outbound matters too for DNS, APIs, updates, and stopping unwanted external connections. |
| “Default deny is always safe if turned on immediately.” | Can cut off management paths, dependent services, or essential network control messages. |
| “A stateful firewall knows who is logged in.” | Network connection state differs from application authentication and authorization. |
| “Blocking all ICMP is more secure.” | Can break PMTUD, network diagnostics, and IPv6 operation. |
| “Allow rules always beat deny rules.” | Precedence depends on platform, order, and effective policy. |
| “Containers obey host input rules like host apps.” | NAT/forwarding may traverse different hooks. |
| “No deny logs means nothing was blocked.” | Logging may be disabled, rate-limited, or sent elsewhere. |

## 12. Scenario Reasoning Exercises

**Assumption:** Server `192.0.2.10` has a default-drop input policy; it allows loopback, established/related, required ICMP, TCP/22 from `192.0.2.0/24`, and TCP/443 from `198.51.100.0/24`. Evaluate the following **new** connection packets based strictly on the described firewall policy:

| Connection | Expected Decision |
| --- | --- |
| `192.0.2.50` → `192.0.2.10:22` | Allow |
| `203.0.113.20` → `192.0.2.10:22` | Drop |
| `198.51.100.5` → `192.0.2.10:443` | Allow |
| `192.0.2.50` → `192.0.2.10:443` | Drop |
| Return packet belonging to an already-allowed flow | Allow if conntrack matches `established`/`related` |
| New SSH connection over IPv6 without a matching IPv6 allow | Drop |

**Self-check questions:**

1. Why must a rule for the management subnet evaluate the source IP visible at the host after NAT or proxies?
2. Why doesn't testing access from `localhost` verify inbound policy from a proxy?
3. When an application calls an external Internet API, which filtering points and outbound flows must be checked?
4. Why can an HTTP request still fail even when a firewall allows the TCP session?
5. When using a VPN, why must you still control source IP, interface, and access rights to internal services?

**Hints:** (1) Firewalls evaluate packets as seen at the filtering point. (2) Loopback and remote access may traverse different processing paths. (3) Host output, routes, VPN/NAT, network firewalls, and destination policies. (4) TLS, certificates, authentication, and application logic sit at higher layers. (5) A VPN creates a transport tunnel; it does not restrict every access permission on its own.

## 13. Summary

A host firewall brings **network access control** right to each endpoint. Effective design requires a clear flow inventory, sensible default policies, least-privilege rules, stateful filtering, IPv4/IPv6 coverage, allow/deny testing, and monitoring logs. Within **SECURITY_NETWORK_SECURITY**, it works alongside segmentation, network firewalls, VPNs, authentication, IDS/IPS, and DNS, cloud, and container protections to build a more secure network architecture.

### Reference Documentation

- **NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy**: firewall policy principles and models.
- **nftables Wiki / Netfilter Project**: tables, chains, hooks, stateful packet filtering.
- **Ubuntu UFW Documentation**: managing and inspecting UFW rules.
- **firewalld Documentation**: zones, services, and firewall configuration on Linux.
- **Microsoft Learn — Windows Defender Firewall with Advanced Security**: profiles, inbound/outbound rules, and PowerShell.
- **RFC 4890 — Recommendations for Filtering ICMPv6 Messages in Firewalls**: considerations when filtering ICMPv6.
