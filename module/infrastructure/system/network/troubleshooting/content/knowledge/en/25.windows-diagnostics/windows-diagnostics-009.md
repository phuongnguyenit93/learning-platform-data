# Isolating VPN Adapters, Hyper-V Virtual Networks, and WSL Environments

## Learning Objectives

After this lesson, you will be able to:

- Trace the path of a connection across **Windows applications, physical adapters, VPNs, Hyper-V virtual switches, Hyper-V VMs, WSL 1, and WSL 2**, identifying where TCP sockets, source IPs, NAT, and DNS queries originate.
- Distinguish **Ethernet/Wi-Fi adapters**, **VPN virtual adapters**, **Hyper-V `vEthernet`**, **Default Switch**, External/Internal/Private virtual switches, and Linux network interfaces inside WSL 2.
- Explain why **a Windows host can reach a service while WSL/VMs cannot**, or why a server listening on localhost inside WSL cannot be reached by other devices.
- Inspect adapters, addresses, prefixes, routes, interface metrics, DNS, VPN profiles, Windows/Hyper-V firewalls, and TCP listeners using commands targeting **the right OS and network namespace**.
- Distinguish **VPN split tunnel/full tunnel, split DNS/NRPT, WSL 2 NAT, and mirrored networking** by actual OS/WSL version and configuration instead of assuming identical behavior across all Windows hosts.
- Use a comparison matrix across **Windows ↔ WSL ↔ Hyper-V VM ↔ VPN ↔ LAN/Internet** to isolate faults at DNS, routing/NAT, firewall, TCP, TLS, or HTTP/gRPC layers.
- Collect logs, packet captures, and incident reports containing **source–destination, protocol, port, timestamp, measurement point, current config, observations, and uncertainties** before proposing edits.

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module, focusing on diagnosing network faults from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP using measurements, packets, and logs instead of guesswork configuration edits.

> **Safety scope:** `api.example.test`, `intranet.corp.example.test`, IPv4 blocks `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and IPv6 `2001:db8::/32` are documentation data. Commands generating traffic, opening listeners, or altering virtual switches, NAT, DNS, firewalls, or VPNs require system owner permission. Inspection commands in this lesson are non-mutating by intent; note that invoking `wsl` commands can **boot a stopped distro**, so consider production impact first.

## 1. Problem: “Windows Has Internet” Does Not Mean WSL or VMs Do

### 1.1. One machine, multiple network stacks

~~~text
                           Windows host
 ┌────────────────────────────────────────────────────────────┐
 │  Browser / PowerShell                                      │
 │         │                                                  │
 │  Windows TCP/IP stack + routes + DNS Client + proxy policy │
 │         │                                                  │
 │   ┌─────┴────────┬───────────────┬────────────────────┐    │
 │   │ Ethernet/WiFi│ VPN adapter   │ vEthernet (switch) │    │
 │   └─────┬────────┴─────┬─────────┴──────────┬─────────┘    │
 │         │              │                    │              │
 │   Physical uplink   VPN tunnel         Hyper-V vSwitch    │
 └─────────┼──────────────┼────────────────────┼──────────────┘
           │              │                    │
      LAN/Internet   Corporate VPN     ┌───────┴──────────┐
                                      Hyper-V VM       WSL 2 VM
                                    (own TCP/IP)      (Linux TCP/IP)
                                                        │
                                                    Linux eth0/
                                                  mirrored interfaces
~~~

This diagram is a conceptual model, not an assertion that every WSL installation connects identically to one switch. Actual topology depends on Windows/WSL version, networking mode, and VPN/Hyper-V settings.

At any moment, three **distinct** TCP connections may exist:

1. Windows browser: `192.0.2.47:51010 → 203.0.113.20:443`.
2. WSL 2 Linux process: `172.24.80.12:43020 → 203.0.113.20:443`, via host NAT.
3. Hyper-V VM: `192.0.2.88:49152 → 203.0.113.20:443`, via External vSwitch.

All three may share one physical NIC yet have **different source IPs, DNS, routes, firewalls, packet counters, and permission scopes**. (1) succeeding never proves (2) or (3) share the same policy or end-to-end path.

### 1.2. Five questions to answer in order

| Question | Example answer | Right tools |
| --- | --- | --- |
| **Where does the process run?** | Windows process, WSL 2 distro, Hyper-V VM | Task/process info, `wsl.exe -l -v`, VM inventory. |
| **Which network namespace/stack?** | Windows host, Linux WSL 2, guest VM | `Get-NetIPConfiguration` on Windows, `ip addr` inside guest. |
| **Who resolves DNS?** | Windows DNS Client/NRPT, Linux resolver, HTTP proxy | `Resolve-DnsName`, `getent`, DNS logs. |
| **Which source IP/route/next hop?** | Ethernet, VPN, NAT VM gateway, mirrored interface | `Find-NetRoute`, `ip route get`, and sockets. |
| **Where are packets restricted?** | Windows/Hyper-V firewall, VPN policy, NAT, vSwitch, server | TCP tests, counters, per-point captures/logs. |

Record **where each command was run** next to every result. A log saying “DNS returned `10.40.5.20`” without noting whether it came from the Windows host or WSL 2 can mislead diagnosis.

## 2. Distinguishing Adapter Names, Virtual Switches, and Network Namespaces

### 2.1. Physical Ethernet/Wi-Fi adapters

A physical adapter ties to a NIC, driver, and LAN link. It has a MAC/link state and can hold IP/gateway config or serve as an uplink for a Hyper-V External switch. A NIC being `Up` does not guarantee it is routed to the target; verify actual routes/sources.

### 2.2. VPN adapters/tunnels

A VPN client may create a tunnel/PPP/TUN virtual NIC, inject internal IP routes, and enforce resolver policies. Sometimes a VPN lacks an obvious `VPN` name depending on vendor/driver; some solutions enforce routing/firewall/filtering invisibly from simple adapter lists.

A connected VPN may **carry only internal prefixes** (split tunnel), route all Internet traffic through the tunnel (full tunnel), or enforce per-app proxies/zero-trust gateways. Never equate `Connected` status with guaranteed VPN transit for a flow.

### 2.3. Hyper-V vSwitch and vEthernet

A **virtual switch** is the virtual switching fabric. **`vEthernet (...)`** visible on the Windows host is a **virtual network adapter** attached to a virtual switch—not a physical NIC. A VM has its own **VM network adapter** connected to the switch.

On an External switch allowing host management OS access, the Windows host's IP may move onto **`vEthernet` of the external switch**, while the physical Ethernet adapter acts as an uplink bound to the switch and no longer carries that IP directly. That is valid topology, **not automatically a broken NIC losing its IP**.

### 2.4. WSL 1 and WSL 2 network differences

- **WSL 1** integrates more directly with the Windows network stack rather than using the separate utility-VM NAT model of classic WSL 2. Do not assume `ip route`/interfaces in WSL 1 represent a separate VM NIC like WSL 2.
- **WSL 2** runs a Linux kernel inside a utility VM with its own network stack. In **NAT** mode, Linux typically gets a private IP and default route to a Windows/HNS/NAT gateway.
- **WSL 2 mirrored networking**, on supported Windows/WSL releases, mirrors certain Windows interfaces/capabilities into Linux, improving VPN/localhost/multicast/IPv6 compatibility in several cases; **behavior and limits still depend on OS/WSL version, configuration, and firewalls**.

Never treat “WSL 2 always NATs via `172.x.x.x`” as absolute truth, because mirrored mode and alternative configurations behave differently.

## 3. A Deployment Diagram to Draw Before Fixing Anything

### 3.1. Hypothetical example: host with VPN, Hyper-V, and WSL

~~~text
                                  Corporate: 10.40.0.0/16
                                            ^
                                            |
                                      VPN adapter
                                   Windows host policy
                                            |
  Public API                               Windows app
  203.0.113.20:443                           |
         ^                                   |
         |                               Windows TCP/IP
         |                                   |
  Ethernet uplink <---- Hyper-V switch / host vEthernet
                            |               |
                      Hyper-V VM          WSL 2 NAT?
                      192.0.2.88        172.24.80.12?
                            |               |
                      guest route       Linux default route
                            |               |
                      guest DNS         Linux DNS resolver
~~~

The question marks matter: WSL may be NAT or mirrored; the VM may attach to an Internal/Private switch rather than an external uplink; VPN policy may block guest forwarding/NAT.

### 3.2. Four directions to separate

1. **Windows → Internet/internal via VPN:** Windows routes, DNS Client, VPN policy.
2. **WSL → Internet/internal via VPN:** Linux routes/DNS, WSL networking mode, HNS/NAT/mirrored, Windows/VPN policy.
3. **Windows → server listening inside WSL:** Windows localhost forwarding/mirrored or WSL IP + host/guest firewalls.
4. **Hyper-V VM ↔ LAN/host/Internet:** VM adapter, vSwitch type, guest IP/routes/DNS, NAT/router/firewalls.

A `ping` on Windows tests only part of (1); it says nothing about (2)–(4).

## 4. Surveying the Windows Host: Adapters, Addresses, and Routes

### 4.1. Record timestamps and interface status

PowerShell (read-only):

~~~powershell
Get-Date -Format o
Get-NetAdapter | Sort-Object ifIndex | Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed,MacAddress
Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,ifIndex,Status
~~~

Hypothetical output example:

~~~text
Name                   ifIndex   Status    LinkSpeed
Ethernet                   7     Up        1 Gbps
Wi-Fi                     14     Up        866 Mbps
VPN A                     28     Up        Virtual
vEthernet (LabExternal)    36     Up        Virtual
vEthernet (Default Switch) 42     Up        Virtual
vEthernet (WSL)            53     Up        Virtual (if shown in this mode)
~~~

Do not assume `vEthernet (WSL)` always exists: it may be hidden, named differently, or absent in mirrored mode/newer WSL releases. Virtual NIC `LinkSpeed` is typically driver-advertised and does not reflect VPN/Internet throughput.

### 4.2. Per-interface IP, prefix, gateway, and DNS

~~~powershell
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength,AddressState
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
~~~

Look closely at:

- Which interfaces carry IPv4, IPv6 link-local `fe80::`, global/ULA?
- Does the VPN adapter have a `/32` IP or prefix, and which DNS servers?
- Is the Windows host IP on physical Ethernet or on `vEthernet (ExternalSwitch)`?
- Which adapters hold `0.0.0.0/0` / `::/0` default gateways and DNS?
- Internal/Default Switch virtual adapters carry private subnets; **they are not outbound Internet gateways by themselves**.

Seeing `172.24.x.x` or `192.168.x.x` on a `vEthernet` **does not prove** it is the WSL subnet, as Hyper-V/ICS/containers create similar prefixes. Confirm via interface name, switch/VM mapping, guest IP, and route state.

### 4.3. Routes and interface metrics

~~~powershell
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetIPInterface -AddressFamily IPv4 | Select-Object InterfaceAlias,InterfaceIndex,AutomaticMetric,InterfaceMetric,ConnectionState
route print -4
route print -6
~~~

**Longest-prefix match** selects more specific routes first; when routes of identical prefix compete, metrics and effective conditions break ties. Example:

~~~text
Destination       NextHop          Interface
0.0.0.0/0         192.0.2.1        Ethernet
10.40.0.0/16      on-link/tunnel   VPN A
172.24.80.0/20    on-link          vEthernet (WSL)
~~~

- Destination `10.40.5.20` usually uses VPN because `/16` is more specific than default.
- Destination `203.0.113.20` usually uses default/uplink unless VPN policy overrides.
- Destination `172.24.80.12` is the virtual switch subnet, typically only for the host–WSL link.

An on-link route to the WSL subnet does not prove WSL has Internet access. Nor can you infer the default route **inside WSL** from the Windows default route; they are separate route tables.

### 4.4. Verifying source/interface choice for a target IP

~~~powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Where supported, output contains `InterfaceAlias`, `SourceAddress`, `RemoteAddress`, and `TcpTestSucceeded`. Distinguish:

- `Find-NetRoute`: expected route/source Windows chooses for that IP in the command's context.
- `Test-NetConnection -Port`: tests TCP connect from PowerShell's context; does not test TLS/HTTP.
- `Get-NetTCPConnection`: shows TCP local/remote addresses of **live sockets**, useful for comparing against expectations.

Apps using HTTP proxies, per-app VPN policies, WSL/VMs, or containers can pick **different paths** than host-shell commands.

### 4.5. Real Windows sockets

~~~powershell
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

If PID is known:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
~~~

`1234` is an illustrative PID. Very short-lived sockets may vanish before sampling; seeing no socket does not mean the app never connected. If the remote IP is a **proxy**, inspect the proxy→origin hop on the proxy rather than treating the browser's peer as the origin.

## 5. Surveying Hyper-V: Which Switch and Can the Guest Reach the Network?

### 5.1. Hyper-V virtual switch types

| Switch type | Connects guests to what? | Default LAN/Internet reachability |
| --- | --- | --- |
| **External** | Physical uplink NIC or external switch mechanism | VM can reach LAN if guest IP/DHCP/ACL/VLAN/port security align; Internet needs gateway/DNS. |
| **Internal** | VM↔VM and host via host `vEthernet` | **No automatic** NAT/Internet. Requires admin-configured routing/NAT for external access. |
| **Private** | VMs on the same private switch without normal host `vEthernet` | **No automatic** host/LAN/Internet access. |
| **Default Switch** | Windows/Hyper-V-managed switch providing convenience NAT/ICS/HNS | Behavior/IP ranges can change; do not treat like a static production router. |

**Default Switch** is Windows-managed and commonly provides NAT/ICS. It differs operationally from an Internal switch you configure manually. `Get-NetNat` may omit Default Switch/WSL NAT managed by HNS/ICS: **empty output there does not prove no NAT exists**.

### 5.2. Listing switches and host adapters

If the Hyper-V PowerShell module and read permissions are present:

~~~powershell
Get-VMSwitch | Select-Object Name,SwitchType,NetAdapterInterfaceDescription
Get-VMNetworkAdapter -ManagementOS | Select-Object Name,SwitchName,MacAddress,Status
Get-NetAdapter | Where-Object Name -Like "vEthernet*" | Select-Object Name,ifIndex,Status
~~~

`Get-VMNetworkAdapter -ManagementOS` lists adapters attached to the **host management OS**, not all VM adapters. For a specific authorized VM:

~~~powershell
Get-VMNetworkAdapter -VMName "LabVM01" | Select-Object VMName,Name,SwitchName,MacAddress,Status
~~~

Replace the VM name with an authorized real VM. Some Windows clients do not enable Hyper-V or lack `Get-VMSwitch`; missing cmdlets **do not prove** the machine lacks WSL networking/HNS or virtual NICs.

### 5.3. External switches can move the host IP to vEthernet

Before creating an External switch:

~~~text
Physical Ethernet: 192.0.2.47/24, GW 192.0.2.1
~~~

After creating an External vSwitch with management OS sharing enabled:

~~~text
Physical Ethernet: NIC uplink bound to vSwitch, may no longer hold direct host IP.
vEthernet (LabExternal): 192.0.2.47/24, GW 192.0.2.1
Hyper-V Guest A: 192.0.2.88/24, GW 192.0.2.1
~~~

This can be **correct design**. If the host loses connectivity after a Hyper-V change, check IP/gateway on `vEthernet`, switch bindings, uplink link state, and VLAN/802.1X/port security; never manually assign the same IP to both physical NIC and `vEthernet`, which risks IP conflicts or broken paths.

### 5.4. VMs have independent MAC/IP/routes

A normal Hyper-V guest runs its own TCP/IP stack. The host passing `Test-NetConnection` to the gateway **does not prove** the VM:

- Holds a valid IP/DHCP lease.
- Is attached to the right vSwitch.
- Has a default route and DNS.
- Is permitted egress under port security/VLAN/Windows firewall/hypervisor policy.
- Is permitted across the host's corporate VPN.

When troubleshooting a VM, inspect IP/routes/DNS **inside the guest**. Windows guests use PowerShell; Linux guests use `ip -br addr`, `ip route`, `resolvectl`, or `getent`. Never substitute the host's route table for the VM's route table.

### 5.5. NAT, ICS, and HNS sit separately from guest routing

~~~text
Guest VM / WSL 2 NAT
   Guest IP 172.24.80.12
        |
        | default route via host-side gateway
        v
Windows HNS / NAT / ICS / firewall
        |
        | source may translate to Windows uplink IP
        v
Ethernet / Wi-Fi / VPN policy
        |
      Remote
~~~

NAT can translate both source IP and source port. If a remote packet capture sees only the host/uplink IP, do not conclude the guest never sent packets. Correlate pre- and post-NAT TCP tuples (timestamps, port mapping/logs, flow contents) within authorized visibility.

**Limitation:** Never assume every Default Switch or WSL 2 mirrored setup matches this NAT diagram identically. Confirm the active mode first.

## 6. VPN: Host Routes Do Not Automatically Grant Guests Network Access

### 6.1. Split tunnel vs. full tunnel

Enterprise routing example:

~~~text
10.40.0.0/16  -> VPN A
0.0.0.0/0     -> Ethernet
~~~

This is typically **split tunnel**: internal prefixes use VPN while public Internet uses the regular uplink. Full tunnels may install a VPN default route, paired `0.0.0.0/1` and `128.0.0.0/1` routes (more specific than `/0`), or other designs. IPv6 may likewise carry separate specific/default routes.

**Never look at a single `0.0.0.0/0` line and declare Internet traffic skips the VPN.** Inspect all routes/metrics, IP families, policies, and socket sources.

### 6.2. Inspecting VPN config without assuming every vendor uses these cmdlets

Built-in Windows VPN profiles can often be queried via:

~~~powershell
Get-VpnConnection
Get-VpnConnection -AllUserConnection
~~~

These cmdlets cover Windows-managed VPN profiles; third-party enterprise clients may not appear or expose policies here. Use adapter state, routes, client logs, and vendor management consoles per permissions.

Some VPN products intentionally block or restrict **traffic forwarded/NATed from VMs/WSL**, even while the Windows host accesses internal resources cleanly. That can be an intentional security policy, not a bug to bypass.

### 6.3. Windows DNS succeeds yet WSL DNS fails

VPNs can apply enterprise namespace DNS via NRPT/split DNS:

~~~text
Windows:
  intranet.corp.example.test -> VPN DNS policy -> 10.40.5.20

WSL 2 NAT:
  Linux resolver -> WSL-provided gateway/DNS proxy/tunneling
         |
         +--> depends on WSL mode/dnsTunneling/Windows VPN policy
~~~

A Linux process inside WSL 2 **does not automatically share the same resolver path** as Windows PowerShell. However, on WSL releases supporting **DNS tunneling**, Linux queries may route through Windows DNS mechanisms better aligned with VPN/NRPT. Never assume DNS tunneling is always on, always off, or automatically solves every VPN setup.

### 6.4. Isolating the VPN data path

When the Windows host reaches `10.40.5.20:443` yet WSL 2 fails:

1. Windows: verify right A/AAAA, source route via VPN, and TCP connect.
2. WSL: verify name → IP **inside Linux**, Linux default/specific routes, and local source.
3. Separate DNS failures from TCP failures by testing the known IP **without modifying resolvers**.
4. Check Windows HNS/NAT/mirrored mode and VPN policy for forwarded/guest traffic.
5. Check host/guest/firewall logs matching exact direction and timestamps, separating drops from server timeouts.
6. If VPN policy forbids guest forwarding, escalate to owners for an approved workflow; **never disable policy or bridge adapters to bypass**.

### 6.5. VPN IPs and source addresses can change after NAT

Pre-NAT:

~~~text
WSL Linux source: 172.24.80.12:50122
Destination:      10.40.5.20:443
~~~

Post-NAT/policy, packets may show a different source IP or fail to enter the tunnel altogether. To confirm, inspect guest TCP sockets, host routing/NAT state where supported, VPN logs, and captures along host/uplink hops. Never treat WSL `ip addr` output as the source IP an enterprise backend will necessarily observe.

## 7. WSL 1, WSL 2 NAT, and WSL 2 Mirrored Networking

### 7.1. Verify distro version first

In Windows PowerShell/CMD:

~~~powershell
wsl.exe --list --verbose
wsl.exe --status
wsl.exe --version
~~~

`wsl.exe --version`/`--status` availability and fields depend on WSL installation type and Windows build; older builds lack some flags. `wsl -l -v` shows distros and VERSION 1 vs. 2, yet **does not necessarily reveal the exact networking mode** or real DNS policy. Record Windows build, WSL version, and distro version when comparing.

### 7.2. WSL 1 lacks the WSL 2 VM NAT model

In WSL 1, networking integrates with Windows differently from the WSL 2 VM. Do not hunt for a `vEthernet (WSL)` and dedicated NAT gateway to explain WSL 1 connections. Still, apps in WSL 1 and Windows can differ in resolver/config/process behavior; **do not assume two tools resolve names identically just because they share a host**.

### 7.3. Classic WSL 2 NAT

~~~text
Linux process in WSL 2
        |
 Linux eth0: private address (e.g., 172.24.80.12/20)
        |
 Linux default route -> virtual gateway (e.g., 172.24.80.1)
        |
 Windows host HNS / NAT / filtering
        |
 Windows Ethernet / Wi-Fi / VPN
        |
 Destination
~~~

Example IPs are illustrative only; WSL subnets/gateways **can change across runs, reboots, or configurations**. The WSL IP is internal to Linux, not the Windows host public IP.

A classic mistake is hardcoding the WSL IP into Windows configs and hitting timeouts after a restart changes the IP. Where Windows ↔ WSL localhost forwarding is supported and active, `localhost` can suit local dev better; for LAN-facing services, evaluate bind addresses and firewalls carefully.

### 7.4. WSL 2 mirrored mode

On supported Windows/WSL builds, mirrored networking can improve:

- Integration with host adapters and VPN paths in several setups.
- Bidirectional localhost connectivity in many scenarios.
- IPv6, multicast, or direct LAN connectivity depending on build/mode.
- Limitations inherent to legacy NAT networking.

**This does not mean** mirrored WSL accepts traffic from every LAN device or bypasses firewalls. Windows Firewall/Hyper-V firewall and VPN policies remain enforced; not every port, protocol, or loopback pattern behaves identically. Actual Windows/WSL build, network config, firewalls, and apps govern real behavior.

If a lab compares both modes, test only in an approved lab with baseline and rollback. Switching WSL networking mode normally edits WSL config and requires `wsl --shutdown`/restart, disrupting running workloads; **never treat it as a harmless read-only test on a user's machine**.

### 7.5. Do not infer mode solely from a 172.x IP

A Linux container, WSL 2 NAT, or Hyper-V VM can share similar private ranges. To verify topology:

- Confirm WSL version/mode from authorized configs and system diagnostics.
- Inspect `ip -br addr` and `ip route` inside the **exact distro**.
- Correlate host-side adapters/vSwitches/HNS and Windows routing.
- Run controlled tests for Windows→WSL, WSL→Windows, and WSL→LAN with exact IPs/ports.
- Record firewalls/policies alongside results; an `eth0` name or `172.` prefix alone does not prove the mode.

## 8. Linux Tools Inside the Right WSL Distro

### 8.1. Confirm the command execution context

On Windows:

~~~powershell
wsl.exe --list --verbose
~~~

When authorized to enter a distro, launch from an interactive terminal or specify the exact distro name; **invoking WSL may boot a stopped distro**, so operators must weigh that side effect beforehand.

Example **inside the Linux shell of the target WSL 2 distro**:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
ip neigh show
~~~

Record:

- Which Linux interfaces hold addresses and whether states are up/down?
- Does Linux have a default route or specific routes to internal VPN subnets?
- Which source IP and interface does `ip route get` choose?
- Is the Linux gateway a NAT gateway under the active mode?
- Does IPv6 have global/ULA addresses and a default route, or only link-local?

Reading Linux routes does not replace checking Windows host routes; in WSL NAT there are **two routing layers**: once in Linux, and again once packets enter Windows routing/NAT/VPN.

### 8.2. DNS from inside Linux

~~~bash
getent ahosts api.example.test
getent ahosts intranet.corp.example.test
cat /etc/resolv.conf
~~~

`getent` checks the distro's libc/NSS name-service path; another app may use DNS-over-HTTPS, a runtime cache, or a custom resolver. `/etc/resolv.conf` may be auto-generated by WSL, managed by the distro/`systemd-resolved`, or customized; reading it **does not necessarily reveal physical upstream DNS or NRPT policies** when DNS tunneling or proxies apply.

If the distro uses `systemd-resolved` and provides the command:

~~~bash
resolvectl status
resolvectl query intranet.corp.example.test
~~~

Do not assume every distro runs `systemd-resolved`. A `nameserver` pointing to a private/gateway IP can be completely valid under WSL DNS tunneling/NAT. **Never immediately overwrite it with public DNS**: that can break enterprise split DNS.

### 8.3. Testing connectivity at the right hop

~~~bash
# Use an authorized endpoint; illustrative syntax.
curl -4 -I --connect-timeout 4 --max-time 12 https://api.example.test/health
curl -6 -I --connect-timeout 4 --max-time 12 https://api.example.test/health
~~~

`-I` sends HEAD; not all services accept HEAD and some backends route it differently from GET. Receiving HTTP 405 still shows TCP/TLS/HTTP worked; pick a service-permitted read-only method. Never pass `-k` to skip TLS validation. Inspect proxy env vars in the exact process context: `http_proxy`, `https_proxy`, and `no_proxy` can send app traffic differently than `ip route get`.

For TCP listeners inside WSL:

~~~bash
ss -ltn
ss -tn
~~~

`ss -ltn` shows listening addresses/ports in that Linux namespace; `ss -tn` shows TCP sockets. An app listening on `127.0.0.1:8080` binds only Linux loopback and does not automatically accept LAN/Windows host connections to the WSL IP.

## 9. Windows DNS, VPN NRPT, and WSL Must Be Tested Separately

### 9.1. Per-interface and namespace DNS on Windows

~~~powershell
Get-DnsClientServerAddress | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClientGlobalSetting
Resolve-DnsName -Name intranet.corp.example.test -Type A
Resolve-DnsName -Name intranet.corp.example.test -Type AAAA
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientNrptPolicy` and options depend on Windows version/module/policy. If unavailable, note the limitation and use authorized VPN/IT tooling. `Resolve-DnsName -Server <IP>` forces querying a specific server and **does not prove** Windows or WSL normally uses that server.

### 9.2. DNS inside WSL

~~~bash
getent ahosts intranet.corp.example.test
cat /etc/resolv.conf
~~~

Three outcomes can occur:

1. **Both Windows and WSL resolve properly** yet WSL TCP times out: prioritize route/NAT/VPN/firewalls—do not edit DNS.
2. **Windows resolves properly, WSL gets NXDOMAIN/timeout:** prioritize DNS tunneling, Linux resolver config, NRPT/split DNS, and proxies; insufficient to blame the enterprise DNS server.
3. **Both Windows and WSL fail resolution:** inspect records/policies, DNS service/servers, and timestamps; could be wrong hostname/suffix or a broader outage.

`getent ahosts` output can list IPv4/IPv6 and repeated lines per NSS; do not treat that order as the exact sequence an HTTP app uses. Always verify the real remote IP from logs/sockets.

### 9.3. DNS tunneling does not replace routing

Even once WSL 2 resolves `intranet.corp.example.test` to `10.40.5.20` via DNS tunneling, TCP traffic to `10.40.5.20` still requires proper routing, forwarding/NAT, and VPN policy allowance. DNS tunneling **does not automatically turn guest flows into authorized host VPN traffic**.

A clean control pair:

~~~text
Windows Resolve-DnsName:   A 10.40.5.20 -> PASS
WSL getent ahosts:        A 10.40.5.20 -> PASS

Windows TCP to 10.40.5.20:443 -> PASS
WSL TCP to 10.40.5.20:443     -> TIMEOUT

Investigation branch: Linux route -> Windows NAT/mirrored -> VPN policy
                      -> firewall -> destination/return route.
No longer prioritize editing the A record.
~~~

### 9.4. Proxies and where DNS occurs

If WSL uses an HTTP(S) proxy, the Linux process connects to the **proxy IP** and the proxy resolves the origin FQDN. Then:

- Linux `getent origin` may fail while HTTP via the proxy still works.
- Linux `ip route get originIP` is not the app socket's route, since the socket targets the proxy.
- Proxy credentials/`NO_PROXY` rules may differ from Windows.
- HTTP 502/504 may come from the proxy upstream rather than WSL NAT.

Record proxy endpoints per permissions without logging in repeatedly or pasting passwords/tokens into tickets. Never pass `--noproxy '*'` to bypass a corporate proxy against policy; if a direct control is authorized, label it clearly as **a different path**, not production app behavior.

## 10. Port Listening, Localhost, and Windows ↔ WSL Connectivity

### 10.1. “localhost” always begs the question: whose localhost?

~~~text
Windows host:
  127.0.0.1:8080 -> Windows loopback listener / forwarding if enabled

WSL Linux:
  127.0.0.1:8080 -> Linux loopback listener of WSL distro/netns

Hyper-V Guest:
  127.0.0.1:8080 -> Guest's own loopback
~~~

Across isolated VMs/network namespaces, `127.0.0.1` and `::1` are **the loopback addresses of each individual network stack**. Windows offering localhost forwarding for WSL 2 does not alter that principle; it merely forwards/routes specific connections when features and conditions align.

In classic WSL 2 NAT, Windows typically supports reaching many Linux services via `localhost` (when enabled/supported); yet WSL→Windows over `localhost` **does not behave identically in reverse** under legacy NAT. In supported mirrored mode, bidirectional localhost improves, though port exceptions, firewall rules, and port collisions still occur.

### 10.2. Linux listener bind address governs who can connect

Hypothetical WSL output:

~~~text
State   Local Address:Port
LISTEN  127.0.0.1:8080
LISTEN  0.0.0.0:9090
LISTEN  [::]:9443
~~~

- `127.0.0.1:8080`: bound to loopback **inside Linux**. Do not assume LAN hosts can reach it via the WSL IP; Windows localhost forwarding may work depending on mode.
- `0.0.0.0:9090`: listening on all IPv4 addresses inside the Linux namespace, **not proof that firewall/VPN/LAN allow external access**.
- `[::]:9443`: listening on IPv6; accepting IPv4-mapped connections depends on socket options/OS, not guaranteed dual-stack.
- A listener bound to the WSL `eth0` IP breaks if the WSL NAT IP changes after a restart.

Read-only commands **inside WSL**:

~~~bash
ss -ltn
ss -tn
~~~

Where permitted and supported, `ss -ltnp` shows process names/PIDs; unprivileged users may not see PIDs/processes owned by other accounts.

### 10.3. Which ports is Windows listening on?

On the Windows host:

~~~powershell
Get-NetTCPConnection -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
~~~

If a Windows process already holds port 8080, a Windows request to `localhost:8080` can hit the **Windows listener** instead of the WSL service. Check PIDs, IPv4/IPv6 local addresses, proxies, and firewalls. Never blame broken localhost forwarding before checking which app owns the port.

### 10.4. Test across three tiers without skipping steps

Suppose an owner-authorized test API in WSL uses port 8080.

**Tier 1 — Inside WSL:**

~~~bash
curl -v --connect-timeout 3 --max-time 8 http://127.0.0.1:8080/health
~~~

If it fails right on Linux loopback, check the app listener, process, protocol/port, and Linux firewall—no need to touch Windows routes yet.

**Tier 2 — Windows host to WSL localhost/guest address:**

~~~powershell
curl.exe -v --connect-timeout 3 --max-time 8 "http://127.0.0.1:8080/health"
~~~

Before testing, confirm no other Windows local service occupies that port and that the WSL mode supports localhost forwarding as expected. In NAT mode you can test the WSL guest IP on the real port if authorized, remembering that the WSL IP changes across restarts and firewall/bind scopes differ.

**Tier 3 — Another LAN machine to the service in WSL:**

LAN connectivity is a **separate path** and does not work automatically just because Windows localhost works. Check WSL networking mode, which IP LAN clients dial, Windows/Hyper-V firewalls, router/VPN policy, and app bind address. NAT mode may require an operations-approved publish/port-forward mechanism; mirrored mode may still require explicit firewall rules. Never expose ports/`portproxy` publicly just “to try”.

### 10.5. Windows host services called from WSL

In legacy WSL 2 NAT, Linux may need to dial the appropriate Windows host/gateway IP rather than `127.0.0.1`; a Windows process bound solely to `127.0.0.1` may be unreachable from the WSL guest IP. Mirrored mode eases localhost access, though not for every port.

How to diagnose:

1. Windows: `Get-NetTCPConnection -State Listen` to verify bind address.
2. WSL: `ip route` and `curl` to **the exact authorized host address**.
3. Ensure you do not confuse the NAT gateway IP with a DNS proxy address.
4. Check Windows Firewall by network profile and guest source, plus Hyper-V firewall where applicable.
5. If the Windows service listens only on loopback, enabling guest access requires engineered binding/forwarding changes, **never disabling the firewall**.

## 11. Layered Firewalls, HNS/NAT, and Security Policies

### 11.1. A connection traverses multiple enforcement points

~~~text
WSL Linux app
  -> Linux sockets / nftables or iptables
  -> WSL VM virtual NIC
  -> Hyper-V / HNS / NAT / virtual switch
  -> Windows host firewall / filtering platform
  -> VPN client policy / tunnel
  -> LAN / cloud security policy / server firewall
  -> server listener
~~~

Not every component necessarily exists separately or runs in this exact order across all modes; treat this as a checklist of potential enforcement points. A **packet blocked** at one layer cannot be fixed by raising DNS timeouts at another.

### 11.2. Inspect Windows Firewall profiles without disabling them

~~~powershell
Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction
~~~

Public/Private/Domain profiles can vary per adapter and network identification. Read relevant inbound/outbound rules scoped by program/port/profile when authorized; avoid dumping all `Get-NetFirewallRule` entries into tickets with unneeded internal policy details.

A firewall rule written for a Windows executable does not automatically apply identically to every WSL 2/Hyper-V VM flow. Where Windows supports **Hyper-V firewall** on that OS/build, inspect VM-scoped policies/rules as well; exact cmdlets and schemas vary by build. Never equate “Windows Firewall allows TCP/8080” with “LAN guest ingress is definitely allowed”.

### 11.3. Hyper-V firewall (where supported)

On systems with appropriate `NetSecurity`/Hyper-V cmdlets, admins can inspect Hyper-V firewall policies for VMs/WSL. Example command names on certain Windows builds:

~~~powershell
Get-Command Get-NetFirewallHyperVVMSetting -ErrorAction SilentlyContinue
Get-Command Get-NetFirewallHyperVRule -ErrorAction SilentlyContinue
~~~

These two commands **only check cmdlet existence** and alter nothing. Availability and schemas depend on Windows build; consult internal standards and team permissions. Never add Hyper-V firewall exceptions or disable profiles before verifying direction, protocol/port, and owner.

### 11.4. Linux firewall and server listener

Inside Linux distros/VMs, `nft list ruleset` or `iptables -S` inspect rules with appropriate privileges; **never assume** every distro uses `iptables` or has special local firewall policies. Do not flush firewall rules over a TCP timeout. Inspect rules for the exact input/output chains and network namespace.

Always verify the listener bind:

~~~bash
ss -ltn
~~~

If the server is not listening on `0.0.0.0:8080` or the target IP, no firewall allow rule can conjure a server. If you see `connection refused`, check for a missing listener or active firewall reject/RST using packets/logs rather than calling it a “broken route”.

### 11.5. Corporate VPNs may intentionally forbid guest tunnel access

VPN security agents can block shared Internet connections, bridged VM traffic, or guest-originated NAT. Confirm this policy with security/network teams. Do NOT:

- Disable VPN clients, EDR, or firewalls to bypass.
- Bridge WSL/Hyper-V onto a corporate NIC outside policy.
- Add temporary default routes/NAT without rollback plans.
- Hardcode public DNS to evade internal NRPT/split DNS.
- Open public listeners on Windows or expose TCP port 8080 to the entire LAN.

Explicitly distinguish **intentional restrictive security policy** from **operational misconfiguration**.

## 12. Host–WSL–VM–VPN Test Matrix

### 12.1. Name each probe before running

Assume authorized endpoints:

- Public HTTPS: `api.example.test:443`.
- Internal VPN: `intranet.corp.example.test:443`, expected IP `10.40.5.20`.
- Test Linux service in WSL: `127.0.0.1:8080` inside Linux, not exposed publicly.
- Lab Hyper-V VM: `192.0.2.88:443` on an approved External switch.

You do not need to run every row: pick the minimal set that rules out competing hypotheses.

| Source → destination | What to verify | Conclusion if FAIL |
| --- | --- | --- |
| Windows → public FQDN | Windows DNS, route, proxy, TCP/TLS | Cannot blame WSL yet. |
| Windows → internal VPN IP | VPN route/data path and policy from host | If FAIL, prioritize VPN/Windows routing itself. |
| WSL → public FQDN | WSL DNS, mode, Linux route, NAT/mirrored | If Windows PASS yet WSL FAIL, suspect guest path differences. |
| WSL → internal VPN IP | WSL route, Windows forwarding, VPN policy | If Windows PASS/WSL FAIL, do not edit public DNS. |
| WSL → Windows host service | Bind, NAT gateway/localhost mode, firewall | Not identical to Windows→WSL. |
| Windows → WSL service | WSL listener, localhost forwarding/mirrored, port collisions | LAN access may still FAIL. |
| LAN peer → WSL service | Exposure/listener/firewall/virtualization/policy | Windows localhost PASS does not prove LAN PASS. |
| Hyper-V VM → LAN/Internet | VM guest IP/route, switch type, uplink/VLAN/policy | Host network PASS is insufficient. |
| Hyper-V VM → internal VPN | Guest forwarding/NAT/bridging and VPN policy | May be blocked by design. |

### 12.2. Keep parameters consistent in every test

Record:

- Exact source: host, which WSL distro, or which VM.
- FQDN and actual remote IP; A/AAAA if dual-stack.
- TCP or UDP, port, HTTP method, SNI/hostname, proxy.
- Interface/source IP, gateway/route, mode (NAT/mirrored/External/Internal).
- ISO 8601 timestamp and clock offset between Windows and Linux.
- Exact result: DNS NXDOMAIN/timeout, TCP refused/timeout, TLS alert, HTTP/gRPC status.
- Related logs/captures and data limits.

Avoid tables stating only “Windows OK / WSL Fail” without specifying **whether OK meant ping, DNS, or HTTPS**. Dissimilar probes cannot be compared directly.

### 12.3. Two-tier tests isolate DNS from the data path

Example in WSL:

~~~text
A. getent ahosts intranet.corp.example.test
B. curl to FQDN via the app's real proxy/config
C. TCP to 10.40.5.20:443 over an approved direct path
~~~

- A fails, C passes: likely DNS/name policy issue, yet verify C targets the real service/network.
- A passes, C fails: prioritize routing/NAT/VPN/firewalls/TCP.
- A passes, C passes, B fails: suspect proxy/TLS/SNI/HTTP/authorization; do not blame DNS.
- Windows A/B/C pass while WSL A/B/C fail: inspect network stack/virtualization differences—**not proof of an HNS bug** until hops are verified.

### 12.4. Bidirectional asymmetry

Windows→WSL localhost PASS while WSL→Windows localhost FAIL under WSL 2 NAT can be normal mode/forwarding asymmetry, not packet loss. Hyper-V VM→Windows host PASS while Windows→VM port is refused can simply be **guest listener bound to loopback** or guest firewall—do not assume the switch is broken.

## 13. Measuring HTTPS, IPv4/IPv6, and Application-Layer Errors

### 13.1. Windows uses curl.exe, not the PowerShell alias

~~~powershell
curl.exe --version
curl.exe -4 --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
curl.exe -6 --connect-timeout 4 --max-time 12 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} total=%{time_total}\n" "https://api.example.test/health"
~~~

In older Windows PowerShell, `curl` may alias `Invoke-WebRequest`. Always call `curl.exe` when passing libcurl flags. `-o NUL` discards the body without saving a file; it still sends requests and exercises the network/service. Pick an authorized read-only GET/health endpoint, never benchmarking with POST/DELETE on live systems.

`http=000` means no valid HTTP response was received during the test, not HTTP status 000 from the server. `-4`/`-6` isolate IP families; one family failing does not prove DNS A/AAAA is wrong—check routes, listeners, firewalls, NAT/mirrored IPv6 support, and TLS.

### 13.2. Linux WSL uses the distro's curl

~~~bash
curl -4 -v --connect-timeout 4 --max-time 12 https://api.example.test/health
curl -6 -v --connect-timeout 4 --max-time 12 https://api.example.test/health
~~~

`curl -v` prints detailed diagnostic data; protect tokens, authorization headers, and secret URLs when saving logs, and never post full traces to public tickets. Linux `curl` and Windows `curl.exe` can differ in SSL backends, proxy env vars, DNS resolution, CA trust, and caching; differing outputs do not automatically imply a routing fault.

### 13.3. Pinning destination IP while preserving hostname/TLS verification

To test a single backend IP when authorized, Windows curl:

~~~powershell
curl.exe --noproxy "*" --resolve "api.example.test:443:203.0.113.20" --connect-timeout 4 --max-time 12 -sS -o NUL "https://api.example.test/health"
~~~

Linux curl inside WSL:

~~~bash
curl --noproxy '*' --resolve 'api.example.test:443:203.0.113.20' --connect-timeout 4 --max-time 12 -sS -o /dev/null 'https://api.example.test/health'
~~~

`--resolve` overrides DNS IP selection for that `host:port` **within the probe**, while the FQDN URL maintains normal SNI/hostname validation. `--noproxy` forces a direct path; **do not use it when policy mandates a proxy**. Passing via IP pinning **does not prove DNS works**; passing with `--noproxy` does not prove production proxies are healthy.

### 13.4. Why TCP connect passes yet HTTPS fails

- TCP SYN/SYN-ACK/ACK finished, yet TLS hostname/certificate chain is invalid.
- Proxy or gateway returned 403/407/502/503/504 due to policy/upstream, not missing routes.
- Hostname resolved to the right IP, yet HTTP virtual host mismatched.
- App requires mTLS, tokens, or client identity missing from curl.
- gRPC uses HTTP/2 and `grpc-status` trailers, not just HTTP status.
- Sending plain HTTP to an HTTPS WSL service port, or vice versa.

Document **the exact failing layer** to avoid “fixing the network” for an app/TLS issue.

## 14. Capturing Packets and Logs at the Right Points for Escalations

### 14.1. Why Windows-host capture alone is insufficient

~~~text
WSL TCP segment (Linux stack)
  C1: Linux eth0 / mirrored interface
      |
  C2: Windows virtual NIC / HNS NAT / virtual switch
      |
  C3: Windows uplink / VPN virtual interface
      |
  C4: Enterprise VPN gateway or backend
~~~

One logical request can have **different source IPs/ports before and after NAT**. Under WSL NAT, capture C1 sees `172.24.80.12` while C3 may see the host/tunnel source IP. Under mirrored mode, mappings and vantage points differ. Never search remote captures for the raw guest IP and claim packets vanished if NAT translates the source.

### 14.2. Choosing capture filters and direction

When authorized inside the Linux guest:

~~~bash
# Example BPF: target destination and TCP/443, only with approved capture permission.
sudo tcpdump -i eth0 -nn -s 256 -c 100 'host 203.0.113.20 and tcp port 443'
~~~

This command may fail if `eth0` is not the active interface in that WSL mode; verify the real interface with `ip -br addr`. `sudo` requires privileges and can capture sensitive data; never run it on user machines outside policy.

On Windows, use Wireshark, `pktmon`/ETW, or organization-approved sensors; tools and syntax vary by Windows build and drivers. **Never install drivers or escalate privileges yourself**, and do not assume capturing `vEthernet` shows all packets traversing VPN/physical NICs. Record interface, filter, timestamps, packet drop stats, and tap point.

### 14.3. Correlating when WSL TCP times out

Suppose the guest sends SYN to `10.40.5.20:443`:

| Observation | Reasonable inference | What needs clarifying |
| --- | --- | --- |
| Guest C1 sees no SYN, app times out | App never sent TCP on listened interface, or capture wrong | DNS/proxy, guest route/source/interface, capture filter. |
| Guest C1 sees SYN, Windows uplink/VPN C3 sees none | HNS/NAT/VPN policy or wrong capture point | Intermediate captures/filters/clocks/routes/counters. |
| C3 sees SYN, gateway/backend C4 sees none | Packet lost or blocked between C3–C4 | VPN/security gateway logs, return path, capture completeness. |
| Backend receives SYN yet sends no SYN-ACK | Listener, firewall, backlog, or backend policy | Server socket/process logs, local firewall. |
| SYN-ACK at C4 yet never returns to guest C1 | Return route/NAT/state/firewall or capture miss | NAT mapping, host/VPN/guest counters. |
| TCP passes yet TLS/HTTP fails | Passed L3/L4 partially; move to L5–L7 | Certificate/SNI, proxy upstream, request ID. |

Never treat “no packet at C3” as sufficient proof that HNS dropped it: the capture may have targeted the wrong NIC, missed encapsulation, followed a policy redirect, dropped frames, or used a proxy.

### 14.4. Timestamps and metadata

Windows and WSL guests can show clock/timestamp skew; record UTC/offsets and request times. Two PCAPs may show different packet sequences or relative TCP sequence bases due to proxies, flows, or WSL namespaces; verify **the same connection** using pre-/post-NAT addresses, raw TCP sequence numbers, and timestamps.

### 14.5. Windows, WSL, VPN, and Hyper-V logs

Evidence sources depend on build and vendor:

- Windows Event Viewer: network profile, DNS Client, Hyper-V, HNS/Host Networking Service where present, Windows Firewall.
- VPN client connection/route/policy logs.
- Hyper-V VM NIC/vSwitch status and guest system logs.
- WSL distro app logs, resolver diagnostics, TCP socket state.
- Gateway/firewall/backend access/error logs matched by request/trace ID.

Never treat an absent log source as proof of “no error”; event channels may be disabled or retention-capped. Never clear or restart HNS/VPN/WSL to force logs before preserving state.

## 15. 12-Step Isolation Workflow

### Step 1 — Describe the fault from the exact process

State “Windows PowerShell reaches `intranet.corp.example.test`, while a Linux process in WSL 2 NAT hits TCP/443 timeout” instead of “VPN lost internet”. Record versions, distro/VM, account, and network context.

### Step 2 — Define flow/destination and timestamp

FQDN, A/AAAA/target IP, TCP/UDP, port, source host, ISO 8601 timestamp with timezone, and exact HTTP/TLS/gRPC error. Do not compare two different IPs/CDNs as the same flow.

### Step 3 — Verify WSL version and Hyper-V topology

`wsl.exe -l -v`, `wsl.exe --status`, switch/VM inventory if present. Record NAT vs. mirrored from real config/evidence rather than guessing from `eth0`.

### Step 4 — Windows host baseline

`Get-NetAdapter`, `Get-NetIPConfiguration -All`, `Get-NetRoute`, `Get-DnsClientServerAddress`, `Find-NetRoute`, `Test-NetConnection`. Record VPN connected state/policy and proxies.

### Step 5 — WSL guest baseline

Inside the running target distro: `ip -br addr`, `ip route`, `ip route get`, `getent ahosts`, `ss`, and resolver state. If the distro is stopped, boot it only with user/owner approval.

### Step 6 — Hyper-V guest baseline when applicable

Check switch type, VM NIC attachment, guest IP/gateway/DNS, link/VLAN/port security. Default/Internal/Private switches do not grant External-style Internet automatically.

### Step 7 — Compare DNS across both environments

If Windows A succeeds while WSL returns NXDOMAIN, check Windows DNS Client/NRPT, WSL DNS tunneling/`resolv.conf`, proxies, and suffixes. If both resolve properly yet TCP fails, move to the data path.

### Step 8 — Compare routes/sources before and after virtualization

Windows `Find-NetRoute`, Linux `ip route get`, VM guest routes, and NAT mappings. Longest prefix + metric governs each stack independently; never assume automatic synchronization.

### Step 9 — Test TCP/HTTPS on the exact port

Windows `Test-NetConnection -Port` or `curl.exe`; WSL `curl` against a read-only endpoint. Preserve hostname/SNI and app proxy policies; TCP PASS does not guarantee HTTP 200.

### Step 10 — Inspect listeners and firewalls per layer

`Get-NetTCPConnection -State Listen`, `ss -ltn`, Windows/Hyper-V firewall where supported, VPN policies, and server ACLs. Separate inbound vs. outbound, Windows↔WSL, guest→WAN, and LAN→guest.

### Step 11 — Correlate multi-point packets/logs if uncertainty remains

Run bounded captures on right interfaces, tracking pre-/post-NAT source IPs, SYN/ACK/ICMP, DNS queries/replies, and drop counters. Align app/VPN/firewall logs by timestamp; never declare a single drop point from a one-sided PCAP.

### Step 12 — Conditional conclusion and changes only after approval

Separate **observed, hypothesis, not proven**, naming failing stage, owner, expected outcome, verification probe, and rollback. Never reset networking, flip VPN/WSL modes, wipe NAT, or disable firewalls purely for an instant “internet works” result.

## 16. Practical Scenario: Windows Host Passes, WSL 2 Fails Internal DNS

**Hypothetical context:** VPN A is connected. Windows PowerShell resolves `intranet.corp.example.test` to `10.40.5.20`; inside WSL 2 NAT, `getent ahosts` fails resolution. Public FQDNs still work inside WSL.

**Question:** Does this prove the corporate DNS server is down? **No.**

**Isolation workflow:**

1. On Windows, capture `Get-DnsClientServerAddress`, `Resolve-DnsName`, `Get-DnsClientNrptPolicy` if supported, and timestamp.
2. Inside the exact WSL distro, inspect `cat /etc/resolv.conf`, `getent ahosts`, and resolver/DoH/proxy settings if any.
3. Verify whether WSL 2 is NAT or mirrored and whether DNS tunneling is supported/active per evidence.
4. Separate short name `intranet` from the full FQDN; inspect search suffixes and NRPT namespaces.
5. Compare DNS lookups to an authorized service across both contexts without logging VPN credentials.
6. Check whether org policy requires internal DNS to traverse Windows DNS Client/VPN.

**Conditional conclusion:** Difference between Windows DNS policy and the Linux resolver path is the strongest candidate; there is no proof an enterprise DNS server is down. **Never hardcode `nameserver 8.8.8.8`** inside WSL to “fix” internal DNS; it usually breaks internal names further.

## 17. Scenario: Both Windows and WSL Resolve Right, Only WSL TCP Times Out

**Context:** Both Windows `Resolve-DnsName` and WSL `getent` return `10.40.5.20`. Windows TCP connect to port 443 succeeds; WSL TCP connect times out.

~~~text
Windows:
  DNS A = 10.40.5.20        PASS
  TCP 10.40.5.20:443       PASS

WSL 2:
  DNS A = 10.40.5.20        PASS
  TCP 10.40.5.20:443       TIMEOUT
~~~

**Investigation steps:**

- Which interface/source/next hop does WSL `ip route get 10.40.5.20` pick?
- In NAT mode, do packets reach Windows host NAT or get blocked/unforwarded?
- Does the VPN client permit forwarded/VM-originated traffic into the tunnel?
- Do WSL/app proxy env vars redirect the remote IP?
- Do Windows host/Hyper-V firewalls or VPN gateway logs show drops for exact tuple/time?
- If captures are authorized, does SYN appear in the guest yet miss which virtual/uplink/VPN hop?

**Conclusion:** Prioritize investigating **the NAT/virtualization/VPN forwarding data path**. Stop guessing DNS edits since both stacks already resolve properly. If VPN forbids guest traffic by design, engage the security team for an officially supported pattern rather than bypassing.

## 18. Scenario: Creating an External vSwitch Causes Host to “Lose Ethernet IP”

**Context:** An engineer creates External switch `LabExternal` sharing the physical uplink with the Windows management OS. Previously physical Ethernet held `192.0.2.47/24`; afterward the IP appears on `vEthernet (LabExternal)`.

**Investigation:**

1. `Get-VMSwitch` confirms `External` and uplink description.
2. `Get-VMNetworkAdapter -ManagementOS` shows the host adapter attached to the switch.
3. `Get-NetIPConfiguration -All` shows the real host IP/gateway on `vEthernet`.
4. `Get-NetRoute` and `Find-NetRoute` show which interface is chosen to targets.
5. If the host still runs TCP/HTTPS cleanly, physical Ethernet lacking a direct host IP **is not automatically an error**.

**Conclusion:** This can be standard External switch topology. If connectivity actually broke, inspect uplink binding, VLAN, MAC/802.1X/port security, and IP/DHCP/gateway on `vEthernet`. Never assign the same static IPv4 to both the physical NIC and `vEthernet` by guesswork.

## 19. Scenario: Hyper-V VM on Private Switch Has No Internet

**Context:** A Hyper-V VM attaches to `LabPrivate` with guest IPv4 `172.20.5.10/24`. The Windows host reaches the Internet, yet the guest cannot.

**Analysis:**

- A Private switch connects VMs on that same switch, **with no host `vEthernet` or LAN uplink by default**.
- Guests can talk to sibling guests on that switch (if L3/firewalls match) yet have no default route to the Internet by design.
- The host having Ethernet/VPN does not automatically NAT a Private switch.
- Inspect guest routes and switch type, then verify against lab requirements.

**Conclusion:** If the lab intends an isolated network, current behavior **matches design**. If Internet is required, infra must design approved uplink/NAT/routing—never bridge a Private switch onto a corporate NIC yourself.

## 20. Scenario: Default Switch NAT Assigns a New IP After Restart

**Context:** A lab VM attaches to Hyper-V Default Switch. A script hardcodes guest IP `172.28.30.12`; after reboot the Windows-managed switch assigns a different IP, and the script times out.

**Verification steps:**

1. `Get-VMSwitch` confirms the VM attaches to `Default Switch`.
2. Read actual guest IP/route/DHCP **post-restart**.
3. Use designed DNS/hostname/endpoint discovery rather than assuming Default Switch's prefix from an earlier boot.
4. Inspect host `Get-NetIPConfiguration` on the related `vEthernet`, plus HNS/ICS diagnostics if present; do not assume `Get-NetNat` lists all mappings.
5. Update the lab test harness/connection target using discovery or managed endpoints.

**Conclusion:** Hardcoding IPs on a Windows-managed switch/NAT breaks across topology changes. Never try to pin Default Switch IPs by deleting/recreating HNS manually without knowing the impact.

## 21. Scenario: API Runs in WSL Yet Windows Localhost Is Refused

**Context:** Inside WSL, `curl http://127.0.0.1:8080/health` passes; on Windows, `curl.exe http://127.0.0.1:8080/health` fails.

**Hypotheses to separate:**

- WSL 2 NAT localhost forwarding is disabled or inapplicable in the current version/config.
- The Linux app binds only loopback and the Windows→WSL path does not support that pattern as expected.
- Another Windows process already occupies port 8080, or security software blocks it.
- The Linux service restarted between tests.
- Windows test hit a proxy or IPv6 `::1` while the WSL listener is IPv4-only, or vice versa.

**Workflow:**

1. WSL `ss -ltn` to inspect listener address/port.
2. Windows `Get-NetTCPConnection -State Listen` to check port ownership.
3. Record WSL NAT/mirrored mode, status, and Windows build.
4. Test from WSL loopback and Windows loopback with **the same method/URL** closely in time.
5. If dialing the WSL IP directly in NAT, note dynamic IP changes and firewall/bind scope; never hardcode.
6. Any forwarding/bind edit requires owner, permissions, and rollback.

**Conclusion:** Success on Linux loopback only proves the listener works **inside Linux**; Windows→WSL is a separate test. Never open all inbound firewall ports to solve one specific dev port.

## 22. Scenario: Windows Reaches WSL Localhost, LAN Peer Fails

**Context:** A developer runs an API in WSL and Windows accesses `http://localhost:8080` fine. A phone on the same Wi-Fi cannot reach `http://<Windows-LAN-IP>:8080`.

**Analysis:**

- Localhost forwarding may serve **only Windows host loopback**, without publishing the service to the LAN.
- The Linux app may bind only loopback.
- Under NAT, there may be no port forwarding from Windows LAN into the guest.
- Under mirrored mode, check inbound exposure/routes and Windows/Hyper-V firewalls; mirrored does not automatically expose every port.
- Wi-Fi client isolation, Public/Private profiles, and host firewalls can also block LAN inbound.

**Conclusion:** Host-local success does not prove LAN reachability. For purely local dev, keep LAN closed. If LAN exposure is approved, engineer inbound rules, bindings, and exposure under least privilege.

## 23. Scenario: WSL Fails to Reach Windows Localhost in NAT Mode

**Context:** Windows runs a dev HTTP server on `127.0.0.1:9000`. Windows `curl` passes; WSL 2 NAT `curl http://127.0.0.1:9000` fails.

**Explanation:** Linux loopback is separate from Windows loopback. Classic WSL 2 NAT does not automatically forward Linux localhost to a Windows listener on the same port. You may need the host-side gateway/host address **provided the Windows server binds that interface**, or a managed forwarding mechanism.

**Distinguish:**

- Does the Windows process bind solely `127.0.0.1` or also the host virtual NIC?
- Does Linux route to the host-side IP and does Windows Firewall permit that source?
- Is WSL NAT or mirrored? Mirrored can support bidirectional localhost on compatible builds, with exceptions.
- Are there port collisions, proxies, or security agents interfering?

**Conclusion:** This may simply be normal loopback isolation. If sharing the service is needed, pick an approach approved by dev/security teams; never blindly flip bindings to `0.0.0.0`, which widens attack surface.

## 24. Scenario: Mirrored WSL Has IPv6 Yet Inbound Is Blocked

**Context:** Mirrored WSL 2 shows IPv6 GUA/ULA, `ip -6 route` has a default, and outbound IPv6 HTTPS works. A LAN host tries connecting to a WSL service on TCP/9443 and times out.

**Investigation:**

1. WSL `ss -ltn` confirms the service actually listens on IPv6 address/port; `[::]` does not guarantee IPv4.
2. Check whether the guest's IPv6 address is LAN-routable rather than unscoped link-local.
3. Verify how Windows/Hyper-V firewall policy handles mirrored ingress on that build.
4. Check Linux firewall, network ACLs, and server auth.
5. Authorized capture on guest/host to see if SYN arrives.
6. If testing by FQDN, verify AAAA and TLS SNI/SAN match the service.

**Conclusion:** Outbound IPv6 PASS does not mean LAN inbound is allowed. Never disable Hyper-V firewall wholesale to test one port; apply a minimal rule with owner/approval.

## 25. Scenario: VPN Intentionally Restricts VM/WSL Traffic

**Context:** Windows host reaches internal resources cleanly over VPN A, while both WSL 2 and Hyper-V VM time out to that internal subnet; public Internet inside the VM still works.

**Controls to verify:**

- Windows host routes via VPN and internal TCP passes.
- Guest DNS A resolves properly, guest route to NAT/uplink exists, yet SYN never enters the corporate tunnel at an authorized observation point.
- VPN client/endpoint security logs record denying forwarded/virtual-NIC traffic or no split-guest support.
- Guest Linux/VM local firewalls and adapter health are verified.

**Conclusion:** When policy actively forbids guest forwarding, that is a security constraint rather than bad DNS. Escalate to adopt the official dev/VM VPN or proxy workflow instead of bridging or bypassing policy.

## 26. Isolation Decision Table

| Evidence | Priority cause | Do NOT conclude |
| --- | --- | --- |
| Windows public TCP PASS, WSL public DNS FAIL | WSL resolver/DNS tunneling/proxy | Physical NIC is definitely broken. |
| Windows corp DNS PASS, WSL corp NXDOMAIN | Split DNS/NRPT, WSL resolver path | Corporate DNS server is down. |
| Both resolve right IP, only WSL TCP times out | Guest route, HNS/NAT/mirrored, VPN/firewall | DNS record is wrong. |
| Windows `/16` route via VPN, guest only virtual default | Two-tier routing and forwarded-traffic policy | WSL automatically inherits all Windows routes. |
| Host IP moves to `vEthernet (External)` | External vSwitch host management path | Physical NIC losing IP is definitely an outage. |
| VM uses Private Switch, no LAN | Switch isolation by design | Windows Internet is broken. |
| Default Switch guest IP shifts post-restart | Dynamic managed NAT/DHCP | Every VM keeps static `172.x`. |
| WSL loopback PASS, Windows loopback FAIL | Localhost forwarding/port collision/bind | Linux server is not running. |
| Windows localhost to WSL PASS, LAN→WSL FAIL | Inbound exposure/firewall/publish policy | WSL NAT cannot run HTTP. |
| WSL→Windows `127.0.0.1` FAIL in NAT | Loopbacks are separate stacks | VPN disconnected. |
| Mirrored outbound PASS, LAN inbound FAIL | Guest listener, Windows/Hyper-V firewall, ACL | Mirrored networking is completely broken. |
| Hyper-V VM → Internet PASS, internal VPN FAIL | VPN guest forwarding policy or internal route | VM DNS is definitely wrong. |
| `Get-NetNat` does not list WSL NAT | NAT managed by HNS/ICS or different mode | No NAT exists. |
| `TcpTestSucceeded=True`, curl HTTPS FAIL | TLS/SNI/certificate/proxy/HTTP | Default gateway is broken. |
| WSL service uses old static IP | Guest IP changed after restart | Physical uplink speed dropped. |
| Wireshark flags TCP retransmission | Network loss, capture gaps, offload, app/queue | A specific virtual switch dropped it. |

## 27. Incident and Handoff Report Template

Data below depicts a **hypothetical scenario**, not the reader's live host state.

~~~yaml
incident_id: NET-WIN-VIRT-20261208-009
lesson: "Isolating VPN Adapters, Hyper-V Virtual Networks, and WSL Environments"
status: investigating
incident:
  symptom: "Windows host reaches internal via VPN, WSL 2 times out"
  affected_scope: "one Windows machine and one WSL 2 distro"
  observed_at: "2026-12-08T10:25:00+07:00"
  timezone: "Asia/Ho_Chi_Minh"
  clock_offset_host_guest: "unverified"
environment:
  windows_build: "read from real host"
  wsl_version: "record wsl.exe --status or --version if supported"
  distro_name: "real distro, unverified"
  distro_type: "WSL 2"
  wsl_networking_mode: "NAT or mirrored; must verify"
  hyperv_installed: "unverified"
  virtual_switch_name: "if any, from inventory"
  vpn_client: "VPN A (hypothetical)"
  vpn_policy: "split tunnel; need to verify guest forwarding"
host:
  physical_uplink: "Ethernet (hypothetical name)"
  physical_ipv4: "192.0.2.47/24"
  vpn_adapter: "VPN A"
  vpn_ipv4: "10.80.7.12"
  vpn_route: "10.40.0.0/16"
  host_dns_policy: "NRPT/adapter DNS; real logs unread"
  host_internal_dns: "A 10.40.5.20; hypothetical"
  host_internal_tcp_443: "PASS in illustrative scenario"
guest:
  linux_iface: "eth0; verify against actual mode"
  linux_ipv4: "172.24.80.12/20; NAT example"
  default_next_hop: "172.24.80.1; NAT example"
  guest_dns_A: "10.40.5.20; hypothetical"
  guest_tcp_443: "TIMEOUT in illustrative scenario"
  guest_listener: "irrelevant for outbound test"
  cpu_or_storage_load: "irrelevant without evidence"
flow:
  origin_fqdn: "intranet.corp.example.test"
  origin_ip: "10.40.5.20"
  destination_port: 443
  transport: "TCP over IPv4"
  host_source_ip_selected: "obtain from Test-NetConnection/socket"
  guest_source_ip_selected: "obtain from ip route get/socket"
  nat_translated_source: "unverified"
  proxy_in_use: "unverified on both Windows and Linux"
measurements:
  windows_adapter_ip_route: "Get-NetAdapter/Get-NetIPConfiguration/Get-NetRoute"
  windows_dns_and_tcp: "Resolve-DnsName/Test-NetConnection"
  guest_ip_route_dns: "ip addr/ip route/getent"
  host_guest_tcp_path: "curl/ss/packet capture when authorized"
  vpn_or_firewall_drops: "insufficient logs yet"
  capture_interface_and_drops: "not yet captured"
observed:
  - "Windows host passed internal access in example"
  - "Guest resolved name properly yet TCP timed out in example"
hypotheses:
  - "Guest traffic does not enter host VPN as expected"
  - "HNS/NAT/mirrored or VPN policy blocks forwarded traffic"
  - "Upstream firewall/return route blocks"
not_proven:
  - "Not yet verified whether SYN left guest and entered uplink vs. tunnel"
  - "Not proven a specific firewall rule dropped traffic"
  - "Not proven DNS tunneling affects data path"
next_actions:
  - "Verify WSL mode, interfaces, and routes across both network stacks"
  - "Correlate pre-/post-NAT source IPs on the host"
  - "Obtain VPN policy and flow-level logs from admin team"
  - "Run multi-point capture only with authorization and clear diagnostic question"
changes_made: "No HNS/WSL/VPN resets; no NAT, DNS, or firewall edits"
evidence_policy: "Restricted access, retention, and avoid tokens/credentials"
owner: "Windows endpoint/virtualization + VPN/network/security"
~~~

A sound report records **exact mode, version, interface names, and real configs**, never treating illustrative placeholders as evidence. For proxies/VPNs, never disclose private keys, auth tokens, VPN credentials, or captures containing sensitive payloads.

## 28. Practice Exercises with Guided Answers

### Exercise A — Are Windows and WSL two separate network stacks?

**Prompt:** Windows `Test-NetConnection 10.40.5.20 -Port 443` passes while Linux WSL 2 NAT `curl` times out. Can you say the VPN is definitely broken?

**Answer:** No. The host VPN path succeeded in the Windows probe; the WSL guest path traverses a separate chain of routes, NAT, firewalls, and policies. Inspect WSL DNS, `ip route get`, NAT/mode, and VPN forwarded-traffic policy.

### Exercise B — Same host, different localhosts

**Prompt:** Linux WSL 2 has a server bound to `127.0.0.1:8080`. Why does Windows `localhost:8080` sometimes fail?

**Answer:** Windows and Linux run separate network stacks. NAT localhost forwarding/mirrored mode have prerequisites, port collisions, and firewall constraints; a Linux loopback listener does not automatically expose via LAN/Windows in every mode. Check `ss -ltn`, Windows `Get-NetTCPConnection -State Listen`, and active mode.

### Exercise C — Host IP moved to vEthernet

**Prompt:** After creating a Hyper-V External switch, the physical NIC loses its IP while `vEthernet (External)` holds `192.0.2.47/24`. Is the host network definitely broken?

**Answer:** No. An External switch can move host TCP/IP onto the management OS `vEthernet`. Verify routes, gateway, uplink link, VLAN, and actual TCP instead of assigning a duplicate IP onto the physical NIC.

### Exercise D — Internal switch has no Internet

**Prompt:** A Hyper-V VM attaches to an Internal switch, gets `172.20.10.3/24`, pings host `vEthernet` successfully, yet cannot reach the Internet. Is that abnormal?

**Answer:** Not yet. An Internal switch by default connects only the host and VMs without automatic NAT or an uplink default route. Internet access requires an admin-approved routing/NAT design.

### Exercise E — Private Switch

**Prompt:** Hyper-V VM A on a Private switch cannot ping the Windows host, yet talks to VM B on the same private switch. Could Windows host firewall be blocking ICMP?

**Answer:** No need to assume that. A Private switch **normally does not connect to the host management OS**, so missing VM↔host connectivity matches design. Check switch type rather than altering firewalls baselessly.

### Exercise F — Default Switch IP changed

**Prompt:** A script used guest IP `172.28.30.12` from a prior run; after reboot, connects time out. First verification step?

**Answer:** Read the current guest IP/route and Default Switch inventory post-reboot; managed NAT/DHCP can assign a different range. Do not delete the switch or HNS service just to recover the old IP.

### Exercise G — Does DNS tunneling fix the VPN data path?

**Prompt:** Once WSL 2 DNS tunneling works, it resolves internal names to `10.40.5.20`, yet TCP still times out. Should you keep changing DNS?

**Answer:** No. DNS already yielded the IP; next check Linux routes, Windows NAT/mirrored mode, VPN forwarding policy, firewalls, server listener, and return path. DNS tunneling does not grant TCP tunnel transit.

### Exercise H — A Windows route absent in Linux

**Prompt:** Windows has `10.40.0.0/16` via VPN. WSL 2 NAT has only a default route via the virtual gateway. Does that prove WSL cannot reach internal subnets?

**Answer:** No. NAT mode normally sends Linux traffic to the host gateway, where Windows applies its own routes and policies; Windows routes are not necessarily mirrored into Linux. Test TCP and inspect actual forwarded traffic.

### Exercise I — VPN may forbid VM sharing

**Prompt:** Host reaches internal networks cleanly, while both Hyper-V guest and WSL 2 NAT are blocked by VPN policy. Should you bridge the VM onto Ethernet to evade the tunnel?

**Answer:** No. That may be intentional security policy. Escalate to VPN/security owners for a supported pattern rather than bypassing via bridging, NAT, or disabling endpoint agents.

### Exercise J — WinNAT not listed

**Prompt:** `Get-NetNat` returns empty, yet WSL 2 NAT reaches the Internet. Is there a contradiction?

**Answer:** Not necessarily. HNS/ICS/WSL networking can manage NAT via mechanisms not shown in `Get-NetNat`. Inspect topology/guest routes and the data path rather than treating empty output as no NAT.

### Exercise K — Mirrored outbound works, LAN inbound times out

**Prompt:** Mirrored Linux WSL 2 reaches IPv6 Internet, yet another laptop cannot reach TCP/9443 inside WSL. Is IPv6 mirrored mode broken?

**Answer:** Not yet. Check IPv6 listener/bind, address/scope, Windows/Hyper-V firewalls, Linux firewall, LAN ACLs/routes, and build version. Outbound PASS does not guarantee inbound allowance.

### Exercise L — Windows service bound to loopback

**Prompt:** A Windows HTTP server listens only on `127.0.0.1:9000`. WSL 2 NAT dialing Windows gateway IP:9000 gets refused. Should you fix VPN routes?

**Answer:** No. The listener binds only Windows loopback; the guest is dialing a different gateway IP. Check service-sharing policy, permitted bindings/forwarding, WSL mode, and firewalls before proposing changes.

### Exercise M — Direct test does not represent proxy

**Prompt:** Windows `curl --noproxy "*"` to the origin succeeds, while the enterprise app via an HTTP proxy returns 502. Can you say the app has no network issue?

**Answer:** No. Direct path and proxy upstream path differ. Inspect proxy logs, upstream DNS/TCP/TLS, policies, and request IDs. Never use direct tests to dismiss proxy failures.

### Exercise N — WSL FQDN differs from Windows

**Prompt:** Windows `Resolve-DnsName` uses NRPT to return an internal IP; WSL Linux `getent` returns NXDOMAIN. Should you edit the machine-wide hosts file?

**Answer:** Not yet. Check DNS mode, generated resolver config, NRPT/split DNS, suffixes, app proxies, and WSL support. Editing hosts hides domain policies and causes long-term breakage.

### Exercise O — SYN seen only in Linux guest

**Prompt:** WSL capture shows SYN to `10.40.5.20:443`, yet the host VPN capture sees nothing. Can you declare an HNS drop?

**Answer:** Not yet. Packets may traverse another interface, undergo NAT translation, be tunnel-encapsulated, be blocked by VPN policy, or miss due to host capture filters/losses. Confirm route/mode and check capture completeness/logs at the right point.

### Exercise P — TCP PASS, HTTPS FAIL

**Prompt:** `Test-NetConnection -Port 443` from Windows passes, yet `curl.exe` reports a certificate name mismatch. Should you change the gateway?

**Answer:** No. L3/L4 TCP connect already succeeded; inspect TLS SNI/hostname/SAN/trust and virtual host config. Testing with an IP literal can trigger name mismatches; use the real FQDN.

### Exercise Q — Public passes, corporate fails in VM

**Prompt:** A Hyper-V VM on an External switch has DHCP and passes Internet HTTPS, yet fails internal VPN access. Does that mean the VM vSwitch is broken?

**Answer:** No. The VM already traverses LAN/public under those conditions; VPN forwarding/tunnel routes, corporate ACLs, guest DNS, or source identity differ. Check target IP, routes, and security policies hop by hop.

### Exercise R — Running multiple repair commands at once

**Prompt:** An on-call engineer proposes disabling Windows Firewall, resetting WSL, deleting HNS NAT, and changing DNS all at once to make “the network work”. Why avoid that?

**Answer:** Simultaneous edits can break other policies/VMs, destroy state, and hide which change mattered. Prioritize a read-only baseline, one hypothesis/test at a time, approvals, rollback, and end-to-end verification on the real endpoint.

## End-of-Session Diagnostic Checklist

1. Recorded **Windows build/WSL version, distro, WSL 1 vs. WSL 2**, and NAT/mirrored mode from evidence?
2. Distinguished **Windows apps**, **WSL Linux processes**, and **Hyper-V VM processes** along with their separate network stacks?
3. Listed **Ethernet/Wi-Fi/VPN/`vEthernet` and `ifIndex`**, avoiding assuming every `Up` adapter is active for the flow?
4. For Hyper-V, confirmed **External/Internal/Private/Default Switch**, host management `vEthernet`, and VM attachments?
5. Checked **Windows IPs, gateways, routes/metrics** and **guest IPs/routes** separately without copying routes between stacks?
6. Checked **Windows/NRPT DNS**, **WSL resolvers**, suffixes, and app/proxy DNS?
7. For VPNs, separated **split tunnel/full tunnel** and **split DNS**?
8. Recorded routes to the **exact destination IP**, source IPs, and pre-/post-NAT 5-tuples?
9. Recognized that system-managed **NAT/ICS/HNS** may not appear completely in `Get-NetNat`?
10. For WSL NAT, accounted for gateway/guest IP changes after restarts without hardcoding stale IPs?
11. Distinguished **Windows `127.0.0.1`**, **Linux/VM `127.0.0.1`**, and WSL localhost forwarding?
12. Read **listener address/port** in the right OS, checking port collisions and IPv4/IPv6 bindings?
13. Checked **Windows Firewall, Hyper-V firewall, Linux firewall, VPN policy, and remote ACLs** per outbound/inbound direction?
14. When Windows TCP passes yet WSL fails, checked **WSL routes, NAT/mode, VPN forwarding, and DNS** before editing host gateways?
15. Ran `curl.exe`/`curl` with exact hostname/SNI and proxies, without using `-k` to hide TLS errors?
16. Noted that `Test-NetConnection` TCP PASS does not prove HTTP/gRPC success?
17. For captures, picked the **exact guest/virtual/uplink/VPN interfaces**, aligned NAT tuples/timestamps, and checked drop counters?
18. Separated **missing packets in a capture** from **actual firewall/network drops**?
19. Protected **VPN credentials, tokens, internal DNS data, and PCAPs** from public tickets?
20. Secured **owner, approval, baseline, rollback, and flow-specific verification** before any change?

## Key Takeaway

**The networks of the Windows host, WSL, and Hyper-V VMs are not automatically the same network even though they run on one physical machine.** A VPN may supply routes/DNS solely to the Windows host; WSL 2 NAT relies on gateway/HNS/NAT and Windows policies, while mirrored mode carries version-dependent capabilities and limits. A Hyper-V External switch can move the host IP onto `vEthernet`, while Internal/Private/Default Switches provide distinct connectivity scopes. Always verify **where the process runs, who handles DNS, which source IP/route is chosen, whether NAT translates the 5-tuple, which port is listening, and which firewall/VPN policy applies at each layer**. Compare Windows vs. guest against the same target, timestamp, and protocol, and conclude from measurements and logs rather than resetting HNS, changing DNS, editing metrics, or opening firewalls by guesswork.
