# Inspecting Windows Firewall, Network Profiles, and Per-Application Policies

## Lesson Objectives

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to build a disciplined method to determine **whether Windows Firewall is actually blocking a connection, which network profile is in effect, and which rules apply to the right application**, rather than seeing an Allow checkmark in the GUI or a TCP timeout and guessing conclusions.

Inspection is placed within a workflow progressing from symptom and impact scope, DNS, IP addressing, and routing through TCP, TLS, and HTTP/gRPC. Windows Defender Firewall (also displayed as Microsoft Defender Firewall on some Windows builds) uses **Windows Filtering Platform (WFP)**. Rules can be managed by local administrators, Group Policy, MDM/Intune, the OS, or other security software. A device can connect to multiple networks simultaneously with distinct **Domain, Private, and Public profiles**. Rules can depend on executable path, Windows service, protocol, local/remote ports, addresses, interfaces, identity, and security conditions.

After this lesson, learners will be able to:

- Distinguish WFP, Windows Firewall policy, firewall rules, network profiles, and policy owners.
- Read the **network category of the exact interface** using `Get-NetConnectionProfile` and the effective Domain/Private/Public policies using `Get-NetFirewallProfile`.
- Inspect **`ActiveStore`** rather than only local rules, identifying the impact of GPO/MDM and local rule merging.
- Read rules alongside **port, address, application, service, interface, and security filters**, avoiding looking for `LocalPort` directly on `Get-NetFirewallRule`.
- Distinguish inbound server **local port** from outbound client **remote port**, TCP from UDP/QUIC, and IPv4 from IPv6.
- Inspect real sockets with `Get-NetTCPConnection`, PID, executable path, and service bindings.
- Combine `Resolve-DnsName`, `Test-NetConnection`, Windows Firewall text logs, Security WFP events, and two-point packet captures.
- Recognize layers outside Windows Firewall: VPN, WFP callouts, EDR, Hyper-V/WSL2, HNS/container networking, cloud security groups, and network firewalls.
- Report **Observed / Inferred / Unknown**, proposing only scoped changes with approval, rollback, and verification evidence.

> **Principle:** A rule named “Allow TCP 8443” does not prove a connection will succeed; a failed `Test-NetConnection` command does not prove Windows Firewall is the cause.

## 1. Opening Problem: An Allow Rule Exists Yet TCP Times Out

A Windows Server receives requests from client `10.10.1.15` to an API at `10.30.0.20:8443`. In the Windows Firewall UI, an administrator sees a rule **Allow MyApp 8443**. The client runs:

```powershell
Test-NetConnection -ComputerName 10.30.0.20 -Port 8443 -InformationLevel Detailed
```

Hypothetical result:

```text
ComputerName     : 10.30.0.20
RemoteAddress    : 10.30.0.20
RemotePort       : 8443
TcpTestSucceeded : False
```

There are at least ten competing hypotheses to distinguish:

1. The rule applies only to the **Domain profile**, while the ingress interface is **Public**.
2. The rule was created **locally**, yet GPO/MDM disables merging local rules.
3. The rule permits only **UDP**, while the client tests **TCP**.
4. The inbound rule specifies **`RemotePort=8443`**, whereas a TCP server needs **`LocalPort=8443`**.
5. The rule applies only to `C:\Apps\MyApp\v1\server.exe`, while the process runs from a `v2` directory.
6. The rule restricts remote source to `10.10.2.0/24` or a different interface type.
7. An effective **Block rule** or an endpoint protection WFP callout drops the flow.
8. The server only **listens on loopback `127.0.0.1`**, not bound to the NIC address.
9. SYN never reached Windows due to routing, VPN, cloud firewall, or an intermediate firewall.
10. The server sent SYN-ACK, yet the reply packet was lost on the return path.

Therefore, trace **client socket/real TCP destination → server interface/profile → listener → effective rule/filter → WFP decision → forward path and return path**, without disabling the firewall to test.

## 2. Architecture: Windows Firewall Is Not All of WFP

### 2.1. Components to recognize

| Component | What it manages/observes | What it does NOT prove by itself |
|---|---|---|
| **Windows Filtering Platform (WFP)** | Network stack filtering/inspection layers, filters, and callouts | That every filter appears as a rule in the firewall GUI |
| **Windows Defender Firewall** | Host firewall policy across Domain/Private/Public and rule conditions | That packets left the host or reached the app |
| **Windows Firewall with Advanced Security** / `wf.msc` | UI for viewing/editing policies and rules | That it represents every WFP provider on the machine |
| **NetSecurity PowerShell** | `Get-NetFirewall*` for querying policies and associated filters | That one cmdlet lists all third-party callouts |
| **GPO/Active Directory** | Machine policies applied from the domain | That domain-joined always equals Domain profile |
| **MDM/Intune** | Device policies pushed via management channel | That local Allow rules can override |
| **VPN/EDR/antivirus network provider** | Can attach its own WFP filters/inspection | That the provider necessarily exposes rules in the GUI |
| **Cloud SG/NACL, router, proxy, WAF** | Policies outside the Windows host | That Windows Firewall will log packets blocked out there |

Do not confuse Windows Defender Antivirus with Windows Defender Firewall. Toggling antivirus is not a standard diagnostic test for a TCP timeout.

### 2.2. Layered diagram

```mermaid
flowchart LR
    C["Client: DNS / Route / Proxy"] --> N["VPN / Network Firewall / Cloud SG"]
    N --> I["Windows NIC or virtual switch<br/>Interface / Profile"]
    I --> W["WFP: Windows Firewall<br/>and other providers"]
    W --> S["TCP/UDP socket<br/>Process or Service"]
    S --> A["TLS / HTTP / gRPC<br/>Business outcome"]
    G["Local / GPO / MDM"] -. "Manages policy" .-> W
    E["EDR / VPN provider"] -. "WFP callout" .-> W
```

This is a conceptual diagram. Exact ordering of WFP layers and virtual datapaths varies by config/version, and not every packet traverses every block. A packet blocked ahead of the Windows NIC generally produces no Windows Firewall event.

### 2.3. Three levels of evidence

- **Rule exists:** an entry in a local store or GUI.
- **Rule is effective:** present in the active policy matching profile, direction, identity, and filters.
- **Rule governed the flow:** a WFP/firewall event, packet/counter, or equivalent evidence confirms the real packet was processed at that point.

Never jump straight from level 1 to level 3.

## 3. Read-Only Windows Inventory Before Searching Rules

This lesson uses PowerShell with the `NetSecurity` module on Windows with appropriate permissions. Windows version, edition, organizational policy, and privileges can alter available cmdlets/fields. If a tool is missing, document the limitation; do not install software or escalate privileges outside procedure.

### 3.1. OS version, adapters, IPs, and DNS

```powershell
Get-ComputerInfo |
  Select-Object WindowsProductName,WindowsVersion,OsBuildNumber

Get-NetAdapter -IncludeHidden |
  Select-Object Name,InterfaceDescription,ifIndex,Status,LinkSpeed

Get-NetIPConfiguration

Get-NetIPAddress |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength

Get-DnsClientServerAddress
```

Outputs can reveal internal IPs, VPN adapters, and system names. Share only relevant excerpts per security policy.

### 3.2. Network category and firewall profiles

```powershell
# NetworkCategory of each connection/interface.
Get-NetConnectionProfile |
  Format-Table Name,InterfaceAlias,InterfaceIndex,NetworkCategory,IPv4Connectivity,IPv6Connectivity

# Effective policy of the three firewall profiles.
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Format-Table Name,Enabled,DefaultInboundAction,DefaultOutboundAction

# Local-rule merge policy and logging.
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Format-List Name,Enabled,AllowLocalFirewallRules,AllowInboundRules,LogBlocked,LogAllowed,LogFileName
```

**Always cross-check both outputs:** `Get-NetConnectionProfile` tells you whether a connection/interface is `DomainAuthenticated`, `Private`, or `Public`; `Get-NetFirewallProfile` tells you the policy of **each profile type**. `Enabled=True` on a profile does not mean every NIC uses that profile.

### 3.3. Hypothetical example

```text
InterfaceAlias       NetworkCategory
--------------       ----------------
Ethernet             DomainAuthenticated
Wi-Fi                Public
vEthernet (Guest)    Public

Name      Enabled   DefaultInboundAction   DefaultOutboundAction
----      -------   --------------------   ---------------------
Domain    True      Block                  Allow
Private   True      Block                  Allow
Public    True      Block                  Allow
```

This is illustrative data, not a guaranteed default policy. If the API flow arrives on `Wi-Fi`/`Public`, a **Domain-only** rule will not match even though the machine is domain-joined.

## 4. Domain, Private, Public: Profile of the Actual Packet Path

### 4.1. Meaning of the three types

- **Domain:** Windows detects/authenticates the domain network via Network Location Awareness and related mechanisms.
- **Private:** network category considered trusted within a scope defined by admin/user/policy.
- **Public:** less trusted network category; inbound policy is usually more restrictive.

**Being domain-joined does not mean every network interface is always `DomainAuthenticated`.** A corporate laptop on guest Wi-Fi, a Windows Server unable to contact a domain controller, or a host with VPN active can show a different profile. Having a matching DNS suffix alone does not confirm the Domain profile.

### 4.2. Multiple NICs can carry multiple profiles simultaneously

```text
Ethernet 10.30.0.20   -> DomainAuthenticated
Wi-Fi 198.51.100.20  -> Public
VPN 10.8.0.20        -> Private or Public, depending on reality
vEthernet (WSL)       -> Separate profile depending on network mode
```

When inspecting a rule with `Profile=Domain`, you must know **which interface the packet entered** at the exact timestamp. Never apply Ethernet's profile to VPN or Wi-Fi.

### 4.3. Inspect the actual path, not just the Wi-Fi label

```powershell
Get-NetConnectionProfile |
  Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,DestinationPrefix,NextHop,RouteMetric

Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,InterfaceMetric,ConnectionState
```

The route table is essential context, yet does not by itself prove packets used the predicted interface: VPNs, source selection, proxies, NAT, and virtual switches can change the observation point. For inbound flows, never assume the server reply route is always the same interface SYN arrived on.

### 4.4. Do not flip Public→Private just to test

Changing `NetworkCategory` can activate **many unrelated rules for file sharing, discovery, and other apps**, not only the failing service. `Set-NetConnectionProfile` is a configuration change; propose it only through the policy owner after confirming cause and risk.

## 5. Inbound/Outbound and Default Action

### 5.1. Two directions relative to the Windows host

A Windows **server** listening on TCP/8443:

```text
Client 10.10.1.15:51500 ---- SYN ----> Windows 10.30.0.20:8443
                                     Inbound, LocalPort=8443
```

A Windows **client** making an outbound HTTPS call:

```text
Windows 10.10.1.15:51500 ---- SYN ----> API 203.0.113.80:443
Outbound, RemotePort=443
```

Do not confuse inbound rules on a client with outbound requests. On a stateful firewall, reply traffic for a permitted connection normally does not require opening inbound ephemeral port ranges en masse. Never create a rule opening all dynamic ports just because a client fetches HTTPS.

### 5.2. Default inbound/outbound policy

```powershell
Get-NetFirewallProfile -PolicyStore ActiveStore |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction
```

Many systems default to inbound Block and outbound Allow, **but organizations can configure otherwise**. `DefaultInboundAction=Block` does not mean all inbound is blocked: matching allow rules can still permit traffic. `DefaultOutboundAction=Allow` does not mean every app can reach the Internet when explicit Block rules or other providers exist.

### 5.3. Block and Allow are not simple iptables chain order

Windows Firewall evaluates matches via policy/WFP, not a sequential list where the top rule always wins. Explicit **Block** generally overrides ordinary **Allow** for overlapping scopes, though exceptions exist for authenticated bypass and IPsec/special conditions. Never claim a “more specific Allow” automatically overrides a general Block.

Inspect **matching conditions, profile, policy source, rule action, security requirements, and WFP decisions**.

### 5.4. Absence of logs does not prove Allow

A connection can be dropped by the default Block action while logging is disabled; an allow rule may generate no audited event. Hence “no DROP seen” does not prove “the host did not block it”.

## 6. Components of a Per-Application Firewall Rule

A Windows Firewall rule has many conditions. Never check only the name and port.

| Condition group | Example | Common mistake |
|---|---|---|
| Enabled | True / False | Rule is visible yet disabled |
| Direction | Inbound / Outbound | Reading outbound instead of server inbound |
| Action | Allow / Block | Filtering only Allow, forgetting Block |
| Profile | Domain / Private / Public / Any | Interface is Public while rule is Domain-only |
| Protocol | TCP / UDP / ICMPv4 / ICMPv6 | UDP/8443 does not open TCP/8443 |
| LocalPort | 8443 | Confusing remote port with server port |
| RemotePort | 443 | Confusing local port with HTTPS target port on outbound |
| LocalAddress / RemoteAddress | Any, IP, CIDR | NAT/VPN changed IP outside rule scope |
| Application/Program | Executable path | New version runs from a different path |
| Service | Windows service name | Shared `svchost`; missing service filter |
| Package | App identity | Packaged app differs from desktop `.exe` |
| Interface / InterfaceType | Ethernet, Wireless, RemoteAccess | Real packets arrive on VPN/virtual adapter |
| Security filter | IPsec/authentication, users/computers | Allow rule still requires authentication |
| Policy source | PersistentStore/GPO/MDM/ActiveStore | Local rule has no effect |

All criteria typically must match simultaneously in a rule. A rule with the right port still fails to match if the executable, profile, subnet, or direction differs.

### 6.1. Example of a rule that looks reasonable yet fails to match

```text
Rule:
  DisplayName   = MyApp inbound 8443
  Action        = Allow
  Direction     = Inbound
  Profile       = Domain
  Program       = C:\Apps\Orders\v1\orders-api.exe
  Protocol      = TCP
  LocalPort     = 8443
  RemoteAddress = 10.10.1.0/24
  InterfaceType = Wired

Actual flow:
  Client source = 10.10.2.15
  Server interface = Wi-Fi, Public
  Process path = C:\Apps\Orders\v2\orders-api.exe
```

The rule mismatches **source subnet, profile, interface type, AND program path**. Opening Any/Any “to fix it” exposes the service without resolving the real mismatch.

### 6.2. Rule identity

`DisplayName` can be duplicated or localized; `Name` and `PolicyStoreSource`/`PolicyStoreSourceType` help identify the rule origin. When a rule is recreated, its name/ID/source can change. Always capture a **snapshot from the time of the incident**.

## 7. Reading Rules and Associated Filters with PowerShell

### 7.1. Finding rules in ActiveStore

The display name below is **hypothetical**; replace it with the real rule on your system:

```powershell
$rules = Get-NetFirewallRule -PolicyStore ActiveStore |
    Where-Object { $_.DisplayName -eq 'MyApp inbound 8443' }

$rules |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource,PolicyStoreSourceType
```

Never assume only one rule shares a `DisplayName`. `ActiveStore` reflects effective policy from `NetSecurity`'s perspective; it does not list every third-party WFP filter. If the list is huge, narrow by `Name`/`Group`/`Direction` or filter in PowerShell rather than pasting the entire ruleset.

### 7.2. Inspecting associated filters

```powershell
$rules | Get-NetFirewallPortFilter |
    Format-Table Protocol,LocalPort,RemotePort

$rules | Get-NetFirewallAddressFilter |
    Format-Table LocalAddress,RemoteAddress

$rules | Get-NetFirewallApplicationFilter |
    Format-Table Program,Package

$rules | Get-NetFirewallServiceFilter |
    Format-Table Service

$rules | Get-NetFirewallInterfaceTypeFilter |
    Format-Table InterfaceType

$rules | Get-NetFirewallInterfaceFilter |
    Format-Table InterfaceAlias

$rules | Get-NetFirewallSecurityFilter |
    Format-List
```

**`Get-NetFirewallRule` does not expose `LocalPort`, `RemoteAddress`, or `Program` directly on the rule object itself.** You must query `PortFilter`, `AddressFilter`, `ApplicationFilter`, and `ServiceFilter`. If a cmdlet/field is unavailable on that OS build, record the limitation rather than concluding the rule has no restrictions.

### 7.3. Inspect Block rules, not just Allow rules

```powershell
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True -Action Block |
    Select-Object Name,DisplayName,Direction,Profile,PolicyStoreSource
```

A list of Block rules only yields **candidates**. To attribute a packet to a rule, check associated filters and the WFP decision. Even with no explicit Block rule, traffic can hit the default Block, another software provider, or a network firewall.

### 7.4. Getting details by Name

```powershell
# Illustrative name only; pick a real Name returned on the target host.
$r = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Demo-Orders-In'
if ($null -ne $r) {
    $r | Format-List Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource
    $r | Get-NetFirewallPortFilter | Format-List
    $r | Get-NetFirewallAddressFilter | Format-List
    $r | Get-NetFirewallApplicationFilter | Format-List
    $r | Get-NetFirewallServiceFilter | Format-List
}
```

### 7.5. Searching by LocalPort—remember Any and port ranges

```powershell
# Narrow example searching exact TCP LocalPort=8443 in active store.
$filters = Get-NetFirewallPortFilter -PolicyStore ActiveStore |
    Where-Object { $_.Protocol -eq 'TCP' -and $_.LocalPort -eq '8443' }

$filters | Get-NetFirewallRule |
    Select-Object Name,DisplayName,Direction,Enabled,Action,Profile
```

Returning zero matches **does not prove** no rule affects the flow: rules may specify `LocalPort=Any`, port ranges, program-only rules, service policies, or another firewall provider. Checking equality on one property **never replaces reading full match conditions**.

## 8. Identifying the Real Process/Service Owning the Socket

### 8.1. Having a listener is a separate condition from firewall Allow

```powershell
# Which IP is the server listening on for TCP/8443?
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,State,OwningProcess

# For a VERIFIED PID from the output above:
Get-Process -Id 4321 |
    Select-Object Id,ProcessName,Path

# Which Windows services share that PID?
Get-CimInstance Win32_Service |
    Where-Object { $_.ProcessId -eq 4321 } |
    Select-Object Name,DisplayName,State,ProcessId,PathName
```

**PID 4321 is illustrative only; substitute the real PID.** One PID can host multiple Windows services, a Windows service can use shared `svchost.exe`, and `HTTP.sys` can host kernel listeners. In those cases, inspecting `ProgramFilter` alone may be insufficient; check `ServiceFilter` and HTTP.sys/URL bindings with tools authorized by the system owner.

### 8.2. Loopback binding cannot be fixed by the firewall

If:

```text
LocalAddress   LocalPort   State
------------   ---------   -----
127.0.0.1      8443        Listen
```

the service listens only on IPv4 loopback and **will not directly accept LAN TCP traffic sent to `10.30.0.20:8443`**. An Allow rule will not make the service bind the NIC. Conversely, `0.0.0.0:8443` is an IPv4 wildcard; it does not prove an IPv6 listener exists on `[::]:8443`.

### 8.3. Path changed after an upgrade

If the program rule specifies:

```text
C:\Program Files\Demo\App\v1\server.exe
```

while the live process runs:

```text
C:\Program Files\Demo\App\v2\server.exe
```

the application filter may no longer match. Do not immediately open `AnyProgram`/`AnyPort` due to security risk; update the app-scoped rule in **the proper policy source** once proven.

### 8.4. Service and package restrictions

Packaged/UWP apps use a different identity model than desktop executables; Windows services may use service-specific filtering. Sharing `svchost.exe` does not mean every service has identical network permissions. Check `AppFilter`, `ServiceFilter`, `SecurityFilter`, and WFP logs instead of treating program path as the sole key.

## 9. Ports, Protocols, and Direction: Four Classic Misconfigurations

### 9.1. Windows server inbound TCP

```text
Client 10.10.1.15:51500 -> Server 10.30.0.20:8443, TCP

Likely relevant server rule:
  Direction=Inbound
  Protocol=TCP
  LocalPort=8443
  RemoteAddress=10.10.1.15 or permitted prefix
```

A `RemotePort=8443` inbound rule on a server would match the client's source port (normally ephemeral), **not** the server's listening port.

### 9.2. Windows client outbound HTTPS

```text
Windows 10.10.1.15:51500 -> API 203.0.113.80:443, TCP

Likely relevant client rule:
  Direction=Outbound
  Protocol=TCP
  RemotePort=443
  RemoteAddress=203.0.113.80 or appropriate prefix
```

Do not create an inbound allow rule for local port 443 on a client just to send outbound HTTPS requests. Return packets for a permitted flow are normally handled statefully by the firewall without opening the entire ephemeral port range.

### 9.3. HTTP/3/QUIC and ICMP

HTTP/3 runs over QUIC/UDP, commonly UDP/443: **TCP/443 Allow does not open UDP/443**. ICMP Echo is not equivalent to TCP/443 connectivity; `PingSucceeded=False` can coexist with `TcpTestSucceeded=True`. Never infer DNS, TCP, TLS, or HTTP faults solely from a ping.

### 9.4. Do not confuse pre-NAT and post-NAT addresses

The server may see source `198.51.100.25` after SNAT instead of the original client `10.10.1.15`. `RemoteAddress` rules must be evaluated against **the IP address at the point where Windows actually inspects the flow**. HTTP headers such as `X-Forwarded-For` are not TCP socket source IPs and do not participate in Windows Firewall rules.

## 10. IPv4, IPv6, Interface Type, and Scope

### 10.1. DNS A/AAAA and network paths

```powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA

Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

`Resolve-DnsName` does not guarantee every app uses the same resolver (due to caches, hosts, DoH, or proxies). When a hostname publishes both A and AAAA, an app may choose IPv6 even though your IPv4 test passed. Verify listeners, firewall address filters, and routes **on the same IP family**.

### 10.2. Multiple adapters and LocalAddress

If a rule restricts `LocalAddress` to `10.30.0.21` while clients connect to `10.30.0.20`, the rule will not match. If a rule restricts `InterfaceType=Wired` while packets arrive over VPN/`RemoteAccess`, it will also fail to match. Avoid guessing interface types solely from the VPN's underlying physical Ethernet.

### 10.3. Scope and identity can change at the exact failure timestamp

Connecting/disconnecting a VPN changes source IP, routes, profile, and the remote address seen by the server firewall. Collect logs from **the exact timestamp** of the failure; a snapshot after VPN disconnects will not faithfully reconstruct the failure state.

## 11. Policy Sources: Local, ActiveStore, GPO, and MDM

### 11.1. Distinguishing local rules from effective rules

```powershell
# Rules stored locally on the host.
Get-NetFirewallRule -PolicyStore PersistentStore |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile

# Effective rules according to NetSecurity.
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object Name,DisplayName,Enabled,Direction,Action,Profile,PolicyStoreSource,PolicyStoreSourceType

# Local-rule merge settings and default actions.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Format-List Name,Enabled,AllowLocalFirewallRules,AllowInboundRules,DefaultInboundAction,DefaultOutboundAction
```

A rule appearing in `PersistentStore` yet missing from `ActiveStore` may be suppressed by policy merge restrictions or config differences. Never assume every local edit takes effect, and never treat `ActiveStore` as **listing all third-party WFP callouts**.

### 11.2. Checking GPOs where applicable

```powershell
gpresult /scope computer /r
```

`gpresult` shows GPOs applied to the computer within current permissions, yet does not fully report **MDM policies** or WFP filters. If the org manages devices via Intune or another agent, collaborate with the policy owner to read desired state and change sources.

### 11.3. Local rule merging disabled

When central policy disables `AllowLocalFirewallRules` on a profile, local Allow rules may be omitted from effective policy or ignored compared to user expectations. Adding more local rules will not help. Requests to permit an application/port/source must be approved and deployed through the proper **GPO/MDM source**.

### 11.4. Policy refresh and drift

Rules added by an admin via the GUI may be reverted/reconciled during policy refresh. If a rule keeps disappearing every few hours, identify **who owns the persistent configuration** instead of repeating manual edits. Capture `ActiveStore` snapshots, policy sources, and refresh timestamps.

## 12. The `wf.msc` UI: Use It Properly, Do Not Stop at “Allow”

Windows Defender Firewall with Advanced Security includes **Inbound Rules**, **Outbound Rules**, **Monitoring**, and rule properties (General, Programs and Services, Protocols and Ports, Scope, Advanced, etc. depending on OS version). Use the UI to:

1. Locate the exact rule by ID/Name/source, not just an easily duplicated `DisplayName`.
2. Check **Enabled, Action, Direction, and Profile**.
3. Inspect **Program/Service, protocol, local/remote ports, source/destination IPs, and interfaces**.
4. Check for overlapping Block rules or authenticated/IPsec conditions.
5. Cross-check with PowerShell **`ActiveStore`**, listener state, and network category.
6. Declare a flow blocked only when supported by WFP/firewall/capture evidence.

**A green checkmark or Allow status in the UI is not an end-to-end test result.**

## 13. Isolating the Failing Layer Before Blaming the Firewall

### 13.1. Layered sequence

```text
Client reports unable to connect
       |
       v
Did hostname resolve right A/AAAA? Did proxy/VPN alter target?
       |
       v
Which endpoint do client route and actual TCP/UDP target?
       |
       v
Did SYN leave the client?
       |
       v
Did SYN reach the Windows NIC/interface/profile?
       |
       +-- No --> Network/Cloud SG/VPN/route/capture
       |
       v
Did WFP permit? Is a local socket LISTENing on right IP:port?
       |
       v
Did SYN-ACK return to client and TCP reach ESTABLISHED?
       |
       v
Are TLS SNI/ALPN/certificate and HTTP/gRPC status valid?
```

### 13.2. Read-only probes

```powershell
# Client-side DNS:
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA

# Client-side TCP connect; does not replace TLS/HTTP checks.
Test-NetConnection -ComputerName api.example.com -Port 8443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.30.0.20 -Port 8443 -InformationLevel Detailed

# Server-side TCP listener:
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,State,OwningProcess

# UDP endpoint if actually UDP/QUIC:
Get-NetUDPEndpoint -LocalPort 443 |
    Select-Object LocalAddress,LocalPort,OwningProcess
```

**Limits:** `TcpTestSucceeded=True` only proves TCP connect succeeded in the probe; it has not verified TLS trust, `Host` header, HTTP response, or gRPC trailers. `TcpTestSucceeded=False` does not specify why SYN received no answer. Verify the real app's DNS if it uses a proxy, DoH, or custom resolver.

### 13.3. Checking the return path

A multi-NIC server may receive SYN on adapter A while sending SYN-ACK back through adapter B or a VPN. Inspect routes to **the source IP the server actually sees post-SNAT**, capturing both forward and return paths. A stateless intermediate firewall can drop SYN-ACK even when Windows Firewall permitted SYN.

## 14. Windows Firewall Logs and Security WFP Events

### 14.1. Firewall text logging may not be enabled

Windows Firewall can log allowed/blocked traffic to a file per profile, yet logging **is not always enabled**. Before reading, inspect log location and active flags:

```powershell
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,LogBlocked,LogAllowed,LogFileName,LogMaxSizeKilobytes
```

A common default path:

```text
%SystemRoot%\System32\LogFiles\Firewall\pfirewall.log
```

Once you confirm the file exists and you have read permissions:

```powershell
Get-Content -LiteralPath "$env:SystemRoot\System32\LogFiles\Firewall\pfirewall.log" -Tail 80
```

**Missing log files or missing DROP lines do not prove Windows Firewall allowed traffic**: logging may be disabled, rotated, stored elsewhere, or packets may have been handled by another WFP provider. Never enable full logging on production casually—it can generate heavy log volume and sensitive metadata.

Illustrative log snippet:

```text
#Fields: date time action protocol src-ip dst-ip src-port dst-port size ...
2026-12-08 02:10:07 DROP TCP 10.10.1.15 10.30.0.20 51500 8443 ...
```

Read the **exact field order in the real file's header**, aligning timezone/clock with client captures and app logs. Never assume “same flow” solely from matching the approximate second and destination port when hundreds of clients connect concurrently.

### 14.2. Windows Security: common WFP events

Certain Security log Event IDs are helpful when the corresponding audit policy **is already enabled**:

| Event ID | General meaning | What to distinguish |
|---|---|---|
| **5152** | Windows Filtering Platform blocked a packet | Packet-level evidence; does not automatically name a Windows Firewall GUI rule |
| **5156** | WFP permitted a connection | Permitted at WFP layer; does not prove TLS/HTTP succeeded |
| **5157** | WFP blocked a connection | Must correlate Filter Run-Time ID, Layer, application, and provider |
| **Policy change events** | A rule/policy changed during the incident window | Policy change differs from individual packet decisions |

Read-only query example without modifying audit settings:

```powershell
$start = (Get-Date).AddMinutes(-30)
Get-WinEvent -FilterHashtable @{
    LogName   = 'Security'
    Id        = 5152,5156,5157
    StartTime = $start
} -MaxEvents 100 |
    Select-Object TimeCreated,Id,ProviderName,Message
```

Events may be absent if **Audit Filtering Platform Connection/Packet Drop** is off, logs wrapped, or your account lacks permission to read Security logs. Enabling auditing or tracing can increase CPU/storage and log sensitivity; it requires owner, approval, duration, and rollback.

### 14.3. A WFP event is not necessarily a Windows Defender Firewall rule

Event 5157 can include a **Filter Run-Time ID** and Layer Name, yet WFP supports multiple providers and callouts. Even when an event shows a block, you cannot automatically attribute it to a GUI rule named “MyApp Allow”. Mapping filter/provider IDs may require **WFP/ETW diagnostic state** and endpoint security team support.

**Safe reporting:** “Observed WFP 5157 matching 5-tuple/timestamp; verifying filter provider” rather than “Windows Firewall rule X blocked it” before mapping.

### 14.4. Log status does not replace packets

Windows firewall text logs, Security WFP events, and packet captures answer different questions:

- **Log/action:** a mechanism recorded a decision matching criteria.
- **PCAP:** whether packets appeared at a specific observation point.
- **Socket/app logs:** whether the process listened, received, replied, or logged an error.
- **Rule inventory:** conditions that could match if a flow traverses that path/profile.

Correlate all four sources for major conclusions; never use a single Allow event to dismiss a TCP return-path timeout.

## 15. Packet Capture at the Right Points and Bidirectional Verification

### 15.1. Valuable measurement points

```text
Client PCAP                Windows Server PCAP           WFP/OS/app logs
-----------                -------------------           ---------------
SYN outbound  ---------->  SYN inbound?                  Firewall decision?
SYN retrans.  ---------->  SYN inbound?                  Listener?
SYN-ACK?      <----------  SYN-ACK outbound?            Return route?
TLS ClientHello -------->  Received at TLS endpoint?     TLS logs?
HTTP request  ---------->  HTTP status/response?         Application logs?
```

**Client sees SYN, server sees none** may indicate an upstream drop, or wrong interface, capture filter, IPv4/IPv6, VPN tunnel, virtual switch, or capture loss. **Server sees SYN without SYN-ACK** is insufficient to blame the firewall alone: listener bind, CPU/backlog, WFP filters, routes, or capture point could all explain it.

### 15.2. Capture tools on Windows

Depending on environment and privileges, you can use:

- Wireshark/Npcap on the real interface.
- PktMon or Netsh trace/ETW approved by administrators.
- Captures at Hyper-V vSwitch, VPN gateway, or cloud flow logs.
- Captures on a Linux client or upstream appliance if tools cannot be installed on Windows.

Capturing packets, enabling traces, or generating ETL/PCAP files can **write disk files, add load, and record sensitive contents**. Check tool/version first, capture only within an authorized window, and never leave full host-wide capture running. This lesson does not require enabling tracing or writing capture files while studying.

### 15.3. Timestamps and NAT mapping

Record at every capture point: host/interface, time window and timezone, dropped packets, filter, snaplen, and source/destination IP:port **at that exact point**. If SNAT/DNAT or a proxy translates flows, the 5-tuple changes. Backends may see the reverse proxy's IP instead of the client's; HTTP `X-Forwarded-For` is not the TCP source.

With a TLS-terminating proxy, client→proxy and proxy→backend are **two separate connections** with independent sequence numbers. Never use a frontend TCP/443 capture to blame WFP drops on backend TCP/8443.

### 15.4. Capture metadata only when sufficient for proof

To determine whether SYN reached the host and SYN-ACK left, you typically need only packet timestamps, addresses/ports, TCP flags, and sequence/ACK numbers—not HTTP bodies or TLS key logs. If files contain bearer tokens, cookies, internal hostnames, or customer data, follow classification and redaction rules before sharing.

## 16. Hyper-V, WSL2, Windows Containers, and VPN: Multiple Firewall Layers

### 16.1. Windows host differs from Linux guest

A Windows machine running Hyper-V or WSL2 can have **`vEthernet`**, virtual switches/NAT/port forwarding, host WFP, and an independent firewall inside the guest. `Get-NetFirewallRule` on the Windows host does not list Linux `iptables`/`nftables` inside a guest. Conversely, a guest opening a TCP port does not prove external LAN clients can reach the host.

### 16.2. WSL2 network mode varies by version

Some WSL2 setups use NAT, while others use mirrored networking depending on Windows/WSL version and config. Never say “WSL2 always uses NAT” or “Windows Allow 8080 is enough for the host to forward packets into the guest”.

Verify:

1. Does the process run on the Windows host or inside the Linux guest?
2. Does the guest listen on `127.0.0.1` or `0.0.0.0`?
3. What are the guest/host IPs, virtual switch, network mode, and actual port exposure?
4. Both Windows WFP/firewall and guest firewall/routes/namespace?
5. What is the real LAN packet source and return path?

Do not create `portproxy`, disable the WSL firewall, or edit virtual switches solely because one TCP probe failed.

### 16.3. Windows containers and HNS

Windows container networking can use **Host Networking Service (HNS)**, vSwitches/NAT, and corresponding policies. An inbound Allow rule on the host does not guarantee a container endpoint has a valid mapping or app listener. Consult runtime/cluster network owners, endpoint metadata, and two-point captures to verify.

### 16.4. VPN/EDR WFP filters

Enabling a VPN can alter routes, DNS, source IP, profile, and active WFP providers. Endpoint security/network protection may block by program or policy without appearing as a GUI rule. If the issue happens only when VPN is on, compare **the same flow before/after VPN**, VPN/EDR logs, and WFP filters/providers; never uninstall VPN or disable EDR as a default test.

## 17. “Allow” Exists Yet Does Not Work: Rapid Cross-Check

### 17.1. Nine conditions to clear

| Step | Question | If mismatched |
|---|---|---|
| 1 | Which **host/guest** owns the flow? | Inspecting the wrong Windows policy store |
| 2 | Which interface receives packets, and what is its **NetworkCategory**? | Rule profile mismatch |
| 3 | Does the app **LISTEN on the right IP:port**? | Binding/startup fault, not necessarily firewall |
| 4 | Are inbound/outbound and TCP/UDP accurate? | Rule does not apply to this connection |
| 5 | Are `LocalPort`/`RemotePort` on the right side? | Rule matches a different port |
| 6 | Are post-NAT source/destination IPs in scope? | `AddressFilter` does not match |
| 7 | Does Program/Service/Package match the real process? | `AppFilter`/`ServiceFilter` does not match |
| 8 | Is the rule in **`ActiveStore`**, or overridden by GPO/MDM? | Local rule is inactive |
| 9 | Are there Block rules or third-party WFP/off-host filters? | Allow rule alone does not guarantee end-to-end |

**Seeing a rule match never proves the packet passed every WFP layer.** Logs and captures are the final verification step.

### 17.2. Signals to switch to another layer

- **TCP connect true, TLS hostname mismatch:** focus on SNI/certificate chain/trust, do not edit firewall.
- **HTTP 403 from WAF:** an HTTP response arrived; investigate WAF/auth/routing.
- **HTTP 502/504 from proxy:** downstream TCP/HTTP may be fine; check upstream connections and backend logs.
- **gRPC 14 UNAVAILABLE:** inspect HTTP/2 stream status/deadlines, proxy upstreams, and transport.
- **DNS NXDOMAIN:** fix query/resolver/suffix before claiming the firewall drops TCP.
- **ICMP echo fails yet TCP 443 succeeds:** ICMP is not equivalent to TCP.

## 18. Query Template for a Specific Flow

Suppose we investigate Windows host `10.30.0.20` and TCP port 8443. This PowerShell snippet is **read-only** and does not assume any rule `Name` exists:

```powershell
# 1. Inspect interfaces and profiles.
Get-NetConnectionProfile |
    Select-Object InterfaceAlias,InterfaceIndex,NetworkCategory

# 2. Effective profile policies.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction,AllowLocalFirewallRules

# 3. Inspect listener if this is a Windows server.
Get-NetTCPConnection -LocalPort 8443 -State Listen |
    Select-Object LocalAddress,LocalPort,OwningProcess

# 4. Candidate enabled inbound rules.
Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True |
    Select-Object Name,DisplayName,Action,Profile,PolicyStoreSource

# 5. Inspect associated filters of a real Name once identified.
$r = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Demo-Orders-In'
if ($null -ne $r) {
    $r | Get-NetFirewallPortFilter
    $r | Get-NetFirewallAddressFilter
    $r | Get-NetFirewallApplicationFilter
    $r | Get-NetFirewallServiceFilter
    $r | Get-NetFirewallInterfaceTypeFilter
}

# 6. Logging policy; do not enable unilaterally.
Get-NetFirewallProfile -PolicyStore ActiveStore |
    Select-Object Name,LogBlocked,LogFileName
```

`Demo-Orders-In` is illustrative only. Hosts with many rules produce large output; prefer targeted filtering and protect metadata. If other tools/netsh/PowerShell require admin rights, do not borrow credentials or disable policies outside procedure.

### 18.1. Comparing a rule against the real flow

| Condition | Real flow | Illustrative rule | Matches? |
|---|---|---|---|
| Direction | Inbound Windows server | Inbound | Yes |
| Protocol | TCP | TCP | Yes |
| LocalPort | 8443 | 8443 | Yes |
| RemoteAddress | 10.10.1.15 | 10.10.2.0/24 | **No** |
| Profile | Public | Domain | **No** |
| Program | `C:\Apps\Orders\v2\server.exe` | `C:\Apps\Orders\v1\server.exe` | **No** |
| Enabled | — | True | Yes, but insufficient |
| Action | — | Allow | Useful only if all conditions match |

This table covers **one rule**, not the entire firewall verdict: other rules, default policy, WFP filters, or network security devices may still apply.

## 19. From Symptom to Discriminating Hypotheses

```text
Client cannot connect to Windows service
        |
        v
Valid DNS A/AAAA and real remote IP/port?
        |
        v
Server socket LISTENing on right IP:port?
        |   \
        |    \-- No: app binding/startup/port
        v
Did SYN packet reach Windows host on right NIC?
        |   \
        |    \-- No: route/VPN/cloud/network/capture
        v
Do NetworkCategory and ActiveStore rules match?
        |   \
        |    \-- No: profile/app/scope/GPO/MDM
        v
WFP block event or firewall log for exact tuple?
        |   \
        |    \-- Yes: map filter/provider/layer
        v
Did server emit SYN-ACK and client receive it?
        |   \
        |    \-- No: outbound WFP/return path/NAT/route
        v
Are TLS/HTTP/gRPC results, retries, and business logic valid?
```

Do not use this flowchart as an automatic blame machine: an app binding error and a policy error can coexist, or packets may never arrive due to a cloud SG while a local rule is also wrong. Pick **measurements that discriminate between competing hypotheses** instead of editing multiple settings at once.

## 20. 12-Step Verifiable Diagnostic Workflow

### Step 1 — Record symptom and scope

“Guest Wi-Fi client TCP/8443 to server `10.30.0.20` times out, domain Ethernet works; failing since 09:10 ICT” is far better than “Windows firewall broken”. Record hostname, IP family, TCP/UDP, source/dest/port, proxy/VPN, and request ID.

### Step 2 — Identify the real endpoint

DNS, proxy, remote socket, and whether the app uses TCP/IPv4, TCP/IPv6, or UDP/QUIC. Do not treat a URL as the 5-tuple when HTTP CONNECT or a reverse proxy sits in front.

### Step 3 — Identify process/listener

On the Windows server: `Get-NetTCPConnection`/`Get-NetUDPEndpoint`, bind address, PID, executable path/service/package. If not listening on the right IP:port, troubleshoot the app first.

### Step 4 — Lock down route/interface/namespace

Adapter alias/index, vEthernet/WSL/VPN, cloud SG/NAT, server return route. Capture on the exact interface and vantage point.

### Step 5 — Verify NetworkCategory

Inspect `Get-NetConnectionProfile` for the failing interface, even if the machine is domain-joined. Record the profile at failure time.

### Step 6 — Read effective firewall profiles

`Get-NetFirewallProfile -PolicyStore ActiveStore`: Enabled, default inbound/outbound, `AllowLocalFirewallRules`, and logging status.

### Step 7 — Read rules with associated filters

Inspect both Allow and Block rules. Read Direction, Profile, Program, Service, Protocol, `LocalPort`, `RemotePort`, `LocalAddress`/`RemoteAddress`, interface, and security conditions. Never treat a nice-sounding Allow name as the answer.

### Step 8 — Identify policy source

GPO, MDM/Intune, local `PersistentStore`, `ActiveStore`, WFP providers/EDR. Record owner and refresh timing; do not apply local edits when central policy overrides them.

### Step 9 — Correlate logs

Firewall text logs and Security 5152/5156/5157 where auditing is enabled, matching timestamp/5-tuple/process/filter ID/layer. Missing logs do not prove allow.

### Step 10 — Capture at two points when needed

Client SYN egress, server SYN ingress, server SYN-ACK egress, and client reply ingress. Record capture loss, NAT mapping, timezone, clock, IP family, and interface. Avoid full payload capture when handshake headers suffice.

### Step 11 — Formulate falsifiable hypotheses

“Domain-only rule misses Public Wi-Fi” predicts a Public interface and no effective allow; if the server receives SYN and sends SYN-ACK, the ingress-SYN-drop hypothesis must be revised. Every new measurement should shift **confidence**, not just add noise.

### Step 12 — Hand off fix to the right owner, retest up to the application layer

Only with sufficient evidence propose a narrow rule scoped by program/service/port/source/profile; deploy via GPO/MDM/local owner with approval, rollback, and positive/negative tests. Verify TCP → TLS → HTTP/gRPC and impact on other endpoints, not just `TcpTestSucceeded=True`.

## 21. Eight Practice Scenarios

### Scenario A — Domain-joined host yet Wi-Fi is Public

**Symptom:** Windows Server is domain-joined, and the Allow TCP/8443 rule is Domain-only. After a VPN/NLA change, the ingress interface shows Public; clients time out.

**Evidence needed:** `Get-NetConnectionProfile` for the exact adapter/time, `ActiveStore` profiles, firewall default inbound/logs, listener, SYN capture, and policy source. If a WFP block matches the packet, the profile mismatch conclusion is strengthened.

**Do not:** Disable the Public profile or switch the entire NIC to Private just to open a port.

### Scenario B — Program path changed after upgrade

**Symptom:** A service upgraded from `v1\server.exe` to `v2\server.exe`; the old Allow rule still points to v1. `Get-NetTCPConnection` shows TCP/8443 LISTEN under v2's PID.

**Tests:** Inspect PID→path, `AppFilter`, `ServiceFilter`, `ActiveStore`, Block rules, and logs. Path mismatch explains why the old rule misses **yet does not prove final DROP by itself** if other rules exist.

**Action:** Propose updating the app-scoped rule in GPO/MDM or with the policy owner; never widen to `AnyProgram`.

### Scenario C — Wrong port and protocol

**Symptom:** Admin claims “port 8443 is open”, yet the rule is Outbound UDP `RemotePort=8443` on the Windows server. Client traffic is Inbound TCP `LocalPort=8443`.

**Tests:** `Get-NetFirewallRule` + `PortFilter`/Direction correlated with the SYN TCP 5-tuple. That rule does not apply to the flow. Propose a rule with the right direction/protocol/port/source if policy allows, without opening all ports.

### Scenario D — Local rule not merged due to GPO

**Symptom:** Allow rule exists in `PersistentStore` but is missing from `ActiveStore`. Profile policy disables local rule merging.

**Tests:** Compare Local/`ActiveStore`, `AllowLocalFirewallRules`, `gpresult`, and MDM owner; confirm the flow is not blocked by another WFP provider.

**Conclusion:** Local rules may have no effect; adding more local rules will not fix the policy source. Route the request to GPO/MDM admins.

### Scenario E — Service listens only on loopback

**Symptom:** On the server `Test-NetConnection 127.0.0.1 -Port 8443` succeeds, while LAN clients connecting to `10.30.0.20` time out. The Allow rule looks valid.

**Evidence:** Listener is strictly `127.0.0.1:8443`. Firewalls cannot make a process listen on the NIC. Inspect app bind/config and reverse proxy design instead of adding Allow rules.

### Scenario F — Source IP changed after VPN/NAT

**Symptom:** Rule `RemoteAddress` permits only `10.10.1.0/24`, whereas VPN requests arrive at the server from `10.8.0.25`. LAN clients work; remote clients time out.

**Tests:** Capture at the server IP post-translation, NAT session mappings, `AddressFilter`, and active profile. Only attribute policy if WFP DROP matches; never edit `RemoteAddress=Any`.

### Scenario G — WSL2/Hyper-V adds networking layers

**Symptom:** An API inside Linux WSL2 listens on port 8080; the Windows host Allows TCP/8080, yet LAN clients cannot connect.

**Tests:** Check WSL networking mode (NAT/mirrored), guest listener IP, host vEthernet, forwarding/NAT, guest firewall, host WFP, and two-point captures. A host Windows rule alone may not deliver traffic into the guest. Do not create `portproxy` blindly before mapping topology.

### Scenario H — SYN-ACK does not return to client

**Symptom:** Server sees SYN arrive, has a listener, and emits SYN-ACK; client only retransmits SYN. No Windows Firewall deny log exists.

**Analysis:** There is no strong evidence blaming inbound Windows Firewall for dropping SYN if the server already generated the reply, though capture point and outbound WFP must still be checked. Inspect server return routes, VPN/cloud SG/firewall state, and client ingress.

**Conclusion:** Prioritize checking the return path rather than opening broad inbound rules or declaring Windows Firewall completely blameless prematurely.

## 22. Complete Case Study: Domain-Only Rule on a Public Interface

A Windows Server has two adapters: domain Ethernet and guest Wi-Fi. An HTTPS service on TCP/8443 listens on IPv4 wildcard. Clients via Ethernet get HTTP 200; clients via Wi-Fi report TCP timeout.

### 22.1. Illustrative evidence table

| Evidence | Result | Meaning |
|---|---|---|
| Server listener | `0.0.0.0:8443 LISTEN`, right PID/path | Not loopback-only |
| Ethernet profile | `DomainAuthenticated` | Domain-only rule can match |
| Wi-Fi profile | `Public` | Domain-only rule does not match |
| `ActiveStore` inbound Allow | TCP `LocalPort=8443`, right Program, Profile Domain | Does not permit Wi-Fi/Public |
| Public `DefaultInboundAction` | Block | Without a matching Allow, likely blocked |
| Wi-Fi ingress PCAP | SYN from real source present | Packet reached host observation point |
| Firewall log | DROP TCP matching tuple/time, clock checked | Block evidence requiring owner mapping |
| Client PCAP | SYN + retransmissions, no SYN-ACK | TCP did not complete |

### 22.2. Separating levels of conclusion

**Observed:** Wi-Fi is Public, the rule is Domain-only, Public default inbound is Block, SYN arrived at the server, and a DROP log matches tuple/timing.

**Strongly inferred:** Windows Firewall policy on the Public interface is likely rejecting this inbound connection.

**Needs confirmation:** Which exact WFP filter/provider emitted the log/action, whether GPO/MDM enforces it, and whether guest clients are meant to access the API or are denied by design.

### 22.3. Verification after an approved change

A narrow policy approved by the security owner should scope **app/service, TCP local port, source CIDR, and proper profile**. Verify from authorized clients that TCP/TLS/HTTP all succeed, and verify out-of-scope clients **remain denied**. Confirm the rule persists across GPO/MDM refreshes rather than testing only a single port.

## 23. Windows Firewall Troubleshooting Report Template

Data in this template is for learning only, not a real incident:

```text
INCIDENT ID          : WIN-FW-DEMO-006
Service              : Orders API / HTTPS tcp/8443
Time window          : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Client/source        : 10.10.1.15:51500
Server/destination   : 10.30.0.20:8443 TCP/IPv4
Proxy/VPN/NAT        : Path verified; not inferred from URL
Windows OS           : Populate version/build from real host
Server process       : Verified PID/path/service
Listener             : 0.0.0.0:8443
Inbound interface    : Wi-Fi, record actual ifIndex
NetworkCategory      : Public at failure time
Profile policy       : Public Enabled=True, DefaultInboundAction=Block
Allow rule           : Domain-only; does not match Public
Block rule           : No specific explicit rule identified yet
Policy source        : GPO/MDM/Local; confirm true source
Local rule merge     : Read from ActiveStore
Address/port filters : TCP LocalPort=8443, RemoteAddress per policy
Client capture       : SYN + retransmissions
Server capture       : SYN ingress, no SYN-ACK seen
Firewall log         : DROP matching tuple/time if present; note absence if missing
Security WFP event   : ID/filter/layer if auditing enabled
Other WFP providers  : Not yet verified
Return path          : Insufficient evidence without return capture
Observed             : Profile/rule mismatch and SYN reaching interface
Inferred             : Host firewall likely blocks inbound flow
Unknown              : Final WFP filter/provider, policy owner
Next test            : Log/5157 filter mapping, two-point capture, ActiveStore
Proposed action      : Owner approves app-scoped rule for real profile/source
Not performed        : Did not disable firewall or flip Public->Private arbitrarily
After-fix verification: TCP/TLS/HTTP OK + out-of-scope negative test
Privacy/retention    : Minimum required data, ACLs and retention per policy
```

### 23.1. Calibrating conclusion statements

| Level | Defensible example | Avoid saying |
|---|---|---|
| **Observed** | “The Domain-only rule in ActiveStore does not match Public Wi-Fi.” | “The whole host definitely drops SYN.” |
| **Inferred** | “DefaultInbound Block plus no matching allow makes host policy suspect.” | “Rule named X is the root cause” without WFP mapping |
| **Confirmed** | “Log/WFP filter ID, PCAP, and tuple/time confirm host drop, with policy source verified.” | “No need to test return path or TLS” |

### 23.2. Owner handoff checklist

```text
[ ] Affected process/service/package, actual executable path/PID
[ ] Source/destination IP:port, TCP/UDP, IPv4/IPv6, proxy/VPN
[ ] Interface alias/index and NetworkCategory at failure time
[ ] ActiveStore firewall profile and default inbound/outbound policy
[ ] Rule action/direction/profile + associated filters
[ ] Local/PersistentStore vs ActiveStore, GPO/MDM merge policy
[ ] Listener LocalAddress and server return route
[ ] Firewall text log, 5152/5156/5157, and filter/provider if available
[ ] Client/server packet captures, timestamps, NAT, capture loss
[ ] Proposed least-privilege change, approval, rollback, negative test
```

## 24. Common Mistakes

- **“Windows is domain-joined so the profile must be Domain.”** Each network connection has its own `NetworkCategory`.
- **“I see Allow 8443 so the host must be reachable.”** Rules also check profile, program, protocol, port, source, interface, and security filters.
- **“Windows Firewall and WFP are a single list.”** WFP includes multiple providers/callouts outside GUI rules.
- **“Allow always beats Block because Allow is more specific.”** Action precedence and policy exceptions exist; evaluate match conditions.
- **“Any Block rule applies to every connection.”** It must match flow/protocol/profile/identity.
- **“A rule in PersistentStore is already active.”** Local merging may be blocked by GPO/MDM.
- **“GPO is the only source of policy.”** MDM/endpoint agents can also enforce policy.
- **“A clear rule name means the real program is allowed.”** Executable path/service/package may differ.
- **“`Get-NetFirewallRule` shows LocalPort directly on the rule.”** You must query the associated `PortFilter`.
- **“`RemotePort=8443` inbound opens server port 8443.”** Typically `LocalPort=8443` is required.
- **“Outbound Allow 443 on a server opens inbound HTTPS.”** Wrong direction and local-vs-remote port.
- **“TCP/443 Allow equals HTTP/3 Allow.”** QUIC uses UDP.
- **“Ping failure means TCP failure.”** ICMP uses different rules and paths.
- **“No 5157 means the firewall did not block.”** Auditing/logging may be disabled.
- **“WFP 5157 definitely means GUI rule MyApp.”** Verify filter ID/provider/layer.
- **“Loopback-only `127.0.0.1` becomes LAN-reachable if you open the firewall.”** Rules do not alter TCP bindings.
- **“IPv4 wildcard proves an IPv6 listener.”** Verify IPv6 separately.
- **“DNS A OK means AAAA/IPv6 is also OK.”** Dual-stack has two distinct paths.
- **“Windows servers always see the client's original IP.”** NAT/proxies can translate the source.
- **“Host firewall rules reflect guest Linux/WSL2 firewalls.”** Host and guest run separate network stacks.
- **“SYN arrived at server with no SYN-ACK must be Windows Firewall.”** Also check listener, other WFP providers, stack, capture, and routes.
- **“Server sent SYN-ACK so client definitely received it.”** Return path can drop it.
- **“`Test-NetConnection` true means HTTPS/gRPC business calls work.”** It only confirms a TCP connect test succeeded.
- **“HTTP 403/502 means Windows Firewall dropped TCP.”** Those are HTTP responses from the application/gateway.
- **“Flipping Public→Private to test is harmless.”** It can expose other rules and weaken security posture.
- **“Disabling the firewall is the fastest test.”** Creates risk, masks root cause, and alters evidence.
- **“Create an Any/Any Allow just to be sure.”** Overly broad, violates policy, and misses the real cause.
- **“Sending raw PCAPs and ActiveStore dumps to vendors is always safe.”** Can expose credentials, topology, and user traffic.

## 25. Self-Assessment Exercises

### Exercise 1 — Domain-joined yet Public

A machine is domain-joined, and `Get-NetConnectionProfile` shows Wi-Fi is Public. The inbound rule is Domain-only. Will that rule definitely match SYN arriving on Wi-Fi?

**Answer:** No. Domain membership differs from an interface's `NetworkCategory`. Check the active profile when packets arrive, `ActiveStore` rules, and WFP evidence.

### Exercise 2 — Wrong direction/port

A Windows server listens on TCP/8443, and the firewall has Outbound UDP `RemotePort=8443`. Does that rule open inbound TCP/8443?

**Answer:** No. Evaluate Inbound TCP `LocalPort=8443` for the proper application/profile/source. Those are two distinct flows.

### Exercise 3 — Program path

Rule Program points to `C:\Apps\v1\server.exe`; the listening PID runs `C:\Apps\v2\server.exe`. What can you state?

**Answer:** The v1 rule may not match the v2 process. Inspect `AppFilter` and the real path, yet still inspect all other rules before claiming the host dropped packets.

### Exercise 4 — Local rule merge

A local Allow rule sits in `PersistentStore` but is missing from `ActiveStore`; policy disables merging local rules. What should you do?

**Answer:** Escalate to the GPO/MDM owner, verify desired state, and deploy the rule via the proper management source instead of repeating local edits.

### Exercise 5 — No listener

`Get-NetTCPConnection -LocalPort 8443 -State Listen` is empty. Is the firewall definitely blocking?

**Answer:** No. Inspect application process/binding/actual port first. A firewall cannot create a socket.

### Exercise 6 — Loopback-only listener

The server LISTENs only on `127.0.0.1:8443`, while clients call `10.30.0.20:8443`. Will adding a broad inbound Allow fix it?

**Answer:** Not directly. The app must bind the proper address or sit behind an approved proxy design before evaluating firewall rules.

### Exercise 7 — Two NICs, two profiles

Ethernet is Domain and Wi-Fi is Public; requests arrive on Wi-Fi. Which profile governs rule evaluation?

**Answer:** Public on the Wi-Fi interface receiving packets, verified via adapter/route/capture.

### Exercise 8 — No WFP events

There are no 5157 events and no firewall DROP logs. Does that prove traffic is allowed?

**Answer:** No. Auditing/logging may be disabled, or packets may be dropped on the network or by another WFP callout; verify with PCAPs and policies.

### Exercise 9 — Event 5157

Security log 5157 matches the 5-tuple/timestamp. Can you immediately blame a specific Windows Firewall Allow rule in the GUI?

**Answer:** No. It is a WFP blocked-connection event; map filter ID/layer/provider instead of guessing the rule.

### Exercise 10 — IPv4 OK, IPv6 times out

IPv4 TCP succeeds while IPv6 times out for the same hostname. What should you inspect?

**Answer:** IPv6 listener, route/source, firewall profiles/address filters, VPN/cloud policy, TCP/IPv6 capture, and return path. IPv4 success does not prove IPv6.

### Exercise 11 — HTTP/3

Only TCP/443 is permitted, yet the browser tries QUIC/UDP 443. Does the rule permit HTTP/3?

**Answer:** No. Verify the actual transport and UDP rule/path or HTTP/2 fallback rather than assuming from the HTTPS URL.

### Exercise 12 — Post-NAT source

The rule specifies `RemoteAddress=10.10.1.0/24`; the server sees source `10.8.0.25` due to VPN NAT. Will the rule definitely match?

**Answer:** Not by default. Inspect the source IP at the Windows evaluation point and NAT mappings rather than switching to `Any` indiscriminately.

### Exercise 13 — Allow and Block

An Allow TCP/8443 rule and an explicit Block rule share the same program/profile/source. Can you ignore Block because Allow looks “more specific”?

**Answer:** No. Inspect match conditions, precedence, policy exceptions, and WFP decisions. Explicit Block normally takes precedence over ordinary rules.

### Exercise 14 — WSL2 unreachable from LAN

A service inside WSL2 listens on `0.0.0.0:8080`, and the Windows host Allows inbound 8080, yet LAN clients cannot connect. What is needed?

**Answer:** Check WSL2 network mode, host/guest IPs, virtual switch/NAT/forwarding, guest firewall, host WFP, and two-point captures. Host Allow alone does not guarantee delivery into the guest.

### Exercise 15 — TCP succeeds, TLS mismatch

`Test-NetConnection -Port 443` is true, yet the app reports certificate hostname mismatch. Is the firewall the first thing to fix?

**Answer:** No. Check TLS SNI/hostname/certificate chain and endpoint selection. TCP already completed in the probe.

### Exercise 16 — SYN-ACK lost

The server receives SYN and sends SYN-ACK, yet the client never receives it. Can you be sure Windows inbound rules dropped SYN?

**Answer:** No; inspect capture points/outbound WFP and the reply path. Prioritize return path/NAT/VPN/cloud firewalls.

### Exercise 17 — GPO refresh

A local Allow rule vanishes from effective policy after a GPO refresh. Is repeatedly recreating it as local admin the right fix?

**Answer:** No. Identify the policy owner/merge settings, fix the approved GPO/MDM source, and verify persistence after refresh.

### Exercise 18 — Sharing logs and PCAPs

A vendor only needs to know whether SYN reached the Windows host. Should you send a full PCAP with HTTPS payloads and the entire ruleset?

**Answer:** Not by default. Share minimized TCP metadata, timelines, and redacted logs within scoped approvals while protecting sensitive data.

---

**Conclusion:** To **inspect Windows Firewall, network profiles, and per-application policies**, follow the sequence **symptom → real DNS/endpoint → route/interface → `NetworkCategory` → `ActiveStore` firewall policy → associated rule filters → program/service listener → WFP/providers/GPO/MDM → logs and bidirectional packet captures → TCP/TLS/HTTP/gRPC**. Apply policy changes only through the right owner with minimal scope, approval, rollback, and verification up through business outcomes. Never guess network configuration edits.
